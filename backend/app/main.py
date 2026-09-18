from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import engine, run_light_migrations
from app.models import Base
from app.routers import (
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

@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    run_light_migrations()
    yield


app = FastAPI(title="Pushkar Irrigation", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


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
