"""FastAPI entrypoint: REST + GraphQL + health + Prometheus metrics."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.api.graphql_schema import graphql_router
from app.api.routes import campaigns, misc, platforms
from app.config import get_settings
from app.core.logging import get_logger, setup_logging, setup_otel

setup_logging()
log = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("api_starting")
    yield
    log.info("api_stopping")


app = FastAPI(
    title="Campaign Intelligence Platform",
    version="1.0.0",
    description="Autonomous discovery and extraction of online promotional campaigns.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(campaigns.router)
app.include_router(platforms.router)
app.include_router(misc.router)
app.include_router(graphql_router, prefix="/graphql")

setup_otel(app)


@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok"}


@app.get("/metrics", tags=["ops"])
async def metrics():
    if not settings.prometheus_metrics_enabled:
        return Response(status_code=404)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
