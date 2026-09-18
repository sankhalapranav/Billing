from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import SessionLocal, engine, run_light_migrations
from app.models import Base
from app.routers import (
    auth,
    boq,
    crops,
    designs,
    farmers,
    invoices,
    land_parcels,
    locations,
    papers,
    products,
    purchases,
    quotations,
    reports,
    sales,
    scheme_files,
    schemes,
    settings,
    stock,
)
from app.services.auth import SESSION_COOKIE_NAME, get_user_for_token

# Paths reachable without a session -- everything else under /api/ requires
# a valid session cookie (checked below). /api/auth/logout is included so
# logging out never itself 401s when the session already lapsed.
PUBLIC_API_PATHS = {"/api/health", "/api/auth/login", "/api/auth/register", "/api/auth/logout"}

@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    run_light_migrations()
    yield


app = FastAPI(title="Pushkar Irrigation", lifespan=lifespan)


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

    token = request.cookies.get(SESSION_COOKIE_NAME)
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
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)


app.include_router(auth.router)
app.include_router(locations.router)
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
app.include_router(invoices.router)
app.include_router(purchases.router)
app.include_router(purchases.suppliers_router)
app.include_router(sales.router)
app.include_router(stock.router)
app.include_router(schemes.router)
app.include_router(reports.router)
app.include_router(settings.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
