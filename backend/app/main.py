from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.assets import router as assets_router
from app.api.health import router as health_router
from app.api.organizations import router as organizations_router
from app.api.pqc import router as pqc_router
from app.api.reports import router as reports_router
from app.api.vendors import router as vendors_router
from app.config import get_settings
from app.database import init_db


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


settings = get_settings()

app = FastAPI(
    title="Q-Ready API",
    description="Quantum-readiness assessment for financial institutions: post-quantum TLS detection, HNDL risk, Mosca migration deadlines, CBOM export and a quantum-safe payment protocol demo.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(organizations_router, prefix="/api")
app.include_router(assets_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(pqc_router, prefix="/api")
app.include_router(vendors_router, prefix="/api")
