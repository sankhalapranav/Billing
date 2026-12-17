import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal, engine, run_light_migrations, startup_migration_lock
from app.models import Base, IdempotencyRecord
from app.routers import (
    auth,
    boq,
    businesses,
    cash_sales,
    credit_debit_notes,
    crops,
    delivery_challans,
    designs,
    farmers,
    invoices,
    land_parcels,
    locations,
    manufacturer_master,
    manufacturer_requests,
    papers,
    products,
    purchases,
    quotation_settings,
    quotations,
    reports,
    required_documents,
    sales,
    scheme_files,
    schemes,
    settings,
    stock,
    vouchers,
)
from app.services.auth import get_user_for_token, resolve_session_token
from app.version import get_version_info

# Paths reachable without a session -- everything else under /api/ requires
# a valid session cookie (checked below). /api/auth/logout is included so
# logging out never itself 401s when the session already lapsed. /api/version
# is public too -- it carries no secret (just a commit hash/build time, see
# app/version.py), and every client (including the Windows launcher, before
# any login) needs to read it to tell whether a newer deploy has landed.
PUBLIC_API_PATHS = {"/api/health", "/api/version", "/api/auth/login", "/api/auth/register", "/api/auth/logout"}

@asynccontextmanager
async def lifespan(_app: FastAPI):
    # The whole schema-mutating startup sequence runs under one Postgres
    # advisory lock (a no-op on SQLite) -- see startup_migration_lock's
    # own docstring for why: Render can start more than one instance
    # against the same database at once, and these steps are only
    # idempotent one-at-a-time, not under real concurrent execution.
    with startup_migration_lock():
        Base.metadata.create_all(engine)
        run_light_migrations()
        # Idempotent (every _seed_* helper checks for existing rows first) --
        # safe to run on every single startup, not just the very first one.
        # Needed here, not just in desktop_app.py's own explicit call before
        # it starts uvicorn, because the cloud deployment (Render) starts
        # this app directly (`uvicorn app.main:app`) with no such wrapper --
        # without this, a fresh cloud database would never get its first
        # admin account, locking everyone out of a brand new deployment with
        # no way to log in at all.
        from app.seed import seed
        from app.services.tenancy import backfill_default_business

        db = SessionLocal()
        try:
            seed(db)
            # One-time multi-business migration (no-op once any Business
            # exists) -- must run after seed() so the "admin" account
            # already exists to receive its owner membership on a brand new
            # database, and after run_light_migrations() above already
            # added the (nullable) business_id columns this reads/writes.
            backfill_default_business(db)
        finally:
            db.close()
    yield


app = FastAPI(title="Pushkar Irrigation", lifespan=lifespan)


# Registered before require_session (below), which in turn is registered
# before CORSMiddleware (further below) -- Starlette wraps middleware in
# reverse of add order (the last one added runs first), so execution
# order per request is CORS -> require_session -> this one -> the route.
# Running after require_session means an unauthenticated retry never
# consumes or checks an idempotency key; running before the route means
# a replayed write never re-executes it.
#
# Lets the offline outbox (frontend/src/lib/offlineOutbox.ts) safely
# resend a queued write it isn't sure actually reached the server (the
# connection could have dropped after the server committed but before
# the client read the reply) without applying it twice -- a numbered
# document created twice, or a stock decrement posted twice, from one
# real offline action. Opt-in: a request with no Idempotency-Key header
# behaves exactly as it always has, so every existing caller (the normal
# online case) is unaffected.
@app.middleware("http")
async def idempotency_guard(request: Request, call_next):
    key = request.headers.get("idempotency-key")
    if not key or request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return await call_next(request)

    db = SessionLocal()
    try:
        existing = db.query(IdempotencyRecord).filter_by(key=key).first()
        if existing:
            return Response(
                content=existing.response_body,
                status_code=existing.response_status,
                media_type=existing.response_content_type,
            )

        response = await call_next(request)
        if response.status_code >= 400:
            # Not cached -- a failed attempt (validation error, 404, etc.)
            # should be free to actually retry, not play back the same
            # failure forever.
            return response

        body = b"".join([chunk async for chunk in response.body_iterator])
        try:
            db.add(
                IdempotencyRecord(
                    key=key,
                    method=request.method,
                    path=request.url.path,
                    response_status=response.status_code,
                    response_body=body.decode("utf-8"),
                    response_content_type=response.headers.get("content-type", "application/json"),
                )
            )
            db.commit()
        except IntegrityError:
            # Two requests with the same key raced each other -- the
            # first one through already recorded it; this one's own
            # route already ran and committed its own side effects once,
            # which is the real guarantee this middleware exists for, so
            # let this response through rather than erroring on it.
            db.rollback()
        return Response(content=body, status_code=response.status_code, media_type=response.headers.get("content-type"))
    finally:
        db.close()


# Registered before CORSMiddleware below so that middleware ends up
# OUTERMOST (Starlette wraps middleware in reverse of add order -- the
# last one added runs first per request). That matters here: a cross-
# origin fetch's preflight OPTIONS request must be answered by
# CORSMiddleware itself, never reach this auth check, and every response
# this middleware returns (including its own 401s) still needs the
# Access-Control-Allow-Origin header CORSMiddleware adds. Getting this
# backwards makes every cross-origin request fail as an opaque CORS
# error in the browser, never as the intended 401 -- caught only by
# testing against real browser fetches, not FastAPI's TestClient (which
# talks ASGI-to-ASGI and never exercises a browser's own preflight).
@app.middleware("http")
async def require_session(request: Request, call_next):
    path = request.url.path
    if not path.startswith("/api/") or path in PUBLIC_API_PATHS:
        return await call_next(request)

    # The cookie is what the desktop build's own browser window sends
    # (same-origin, so SameSite=Lax cookies work fine). The Android app
    # is a different story: it isn't served by this process at all (its
    # assets are bundled into the APK), so every request it makes to the
    # shop PC's address is cross-origin, and a plain-HTTP LAN connection
    # can't use SameSite=None (that requires Secure/HTTPS) to carry a
    # cookie cross-origin anyway. Authorization: Bearer sidesteps all of
    # that -- the same opaque session token, just carried as a header
    # the app attaches itself instead of one the browser manages. A
    # plain top-level navigation (window.open, used for every print/PDF/
    # export link -- see frontend's api.printUrl) can't attach a custom
    # header either, only a cookie or a query string, hence the third
    # fallback -- see resolve_session_token's own docstring for why this
    # exact precedence is shared with /api/auth/logout rather than
    # reimplemented there.
    token = resolve_session_token(request)

    db = SessionLocal()
    try:
        user = get_user_for_token(db, token) if token else None
    finally:
        db.close()

    if not user:
        return JSONResponse({"detail": "Not authenticated"}, status_code=401)

    request.state.user = user
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        # The Android app's own WebView origin (Capacitor's default for
        # an app talking to a different host -- the shop PC's LAN
        # address -- over plain HTTP, not a real web origin at all, but
        # still the Origin header Capacitor's WebView sends).
        "https://localhost",
        "capacitor://localhost",
        "http://localhost",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)


app.include_router(auth.router)
app.include_router(businesses.router)
app.include_router(locations.router)
app.include_router(manufacturer_master.router)
app.include_router(manufacturer_requests.router)
app.include_router(crops.router)
app.include_router(farmers.router)
app.include_router(land_parcels.router)
app.include_router(land_parcels.govt_router)
app.include_router(scheme_files.router)
app.include_router(designs.router)
app.include_router(boq.router)
app.include_router(papers.router)
app.include_router(products.router)
app.include_router(quotations.router)
app.include_router(quotation_settings.router)
app.include_router(invoices.router)
app.include_router(purchases.router)
app.include_router(purchases.suppliers_router)
app.include_router(sales.router)
app.include_router(stock.router)
app.include_router(schemes.router)
app.include_router(reports.router)
app.include_router(required_documents.router)
app.include_router(settings.router)
app.include_router(vouchers.router)
app.include_router(credit_debit_notes.router)
app.include_router(delivery_challans.router)
app.include_router(cash_sales.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/version")
def version():
    # See app/version.py's own docstring for why this is one shared
    # version/commit/build-time triple, not separate frontend/backend
    # numbers. Every client (Windows launcher, Android, web) polls this
    # to show an "About"/version panel and to notice a newer deploy has
    # landed since the page was first loaded -- see Settings.tsx.
    return get_version_info()


# Desktop/production mode: one process serves both the API above and the
# built frontend, so the shop opens a single window/port instead of two
# dev servers. Only wired up when a build actually exists (`npm run
# build` -> frontend/dist) -- absent in the normal pytest/dev workflow,
# so this never affects those.
FRONTEND_DIST = Path(
    os.environ.get("PUSHKAR_FRONTEND_DIST", Path(__file__).resolve().parent.parent.parent / "frontend" / "dist")
)


class _ImmutableAssetFiles(StaticFiles):
    """Vite names every asset in /assets after a hash of its own content
    (index-Bh8gmmZu.js, ...) -- the same filename can only ever mean the
    same bytes, forever, across every future deploy too. That's exactly
    what Cache-Control: immutable is for: tell the browser (and the
    Windows desktop app's own persistent browser profile -- see
    desktop_app.py) it never needs to re-check this specific file again,
    which is both safe and a real win for repeat loads. index.html
    itself is NOT served from here -- see the no-cache header added to
    it below instead, which is the one file that has to be re-checked
    on every load so a new deploy is ever noticed at all."""

    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp


if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", _ImmutableAssetFiles(directory=assets_dir), name="frontend-assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        # Registered last, so every /api/* route above already had first
        # claim -- this only ever sees paths nothing else matched. A
        # stray /api/... path still reaching here is a real 404, not the
        # SPA shell.
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404)
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file() and full_path != "index.html":
            return FileResponse(candidate)
        # The one file every client must re-check on every load, never
        # cache unconditionally -- it's the only thing that references
        # which hashed /assets/* files are current. no-cache (not
        # no-store) still lets the browser keep a copy and revalidate it
        # with the ETag FileResponse already sends, so a normal reload
        # that finds nothing changed is still a cheap 304, not a full
        # re-download -- this is what makes a stale copy in the Windows
        # app's own long-lived browser profile (desktop_app.py's
        # --user-data-dir) impossible to get stuck on for more than one
        # load, without losing the benefit of caching entirely.
        return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-cache"})
