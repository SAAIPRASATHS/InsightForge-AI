"""
InsightForge AI — Backend Entry Point
FastAPI application factory with all middleware, routers, and startup events.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import time

from core.config import settings
from core.database import init_db
from core.logging_config import setup_logging
from api.routers import (
    auth,
    projects,
    datasets,
    agents,
    insights,
    ml,
    forecasting,
    anomalies,
    chat,
    reports,
    whatif,
    risk,
    health_score,
)

# ─── Setup Logging ────────────────────────────────────────────────────────────
setup_logging()

# ─── Rate Limiter ─────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: startup and shutdown events."""
    # Startup
    await init_db()
    yield
    # Shutdown (cleanup if needed)


# ─── FastAPI App ──────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    description="An Autonomous Business Intelligence Platform powered by AI Agents",
    version=settings.APP_VERSION,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# ─── Middleware ───────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Track request processing time."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    return response


# ─── Exception Handlers ───────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred.",
            "type": type(exc).__name__,
        },
    )


# ─── API Routers ──────────────────────────────────────────────────────────────
API_PREFIX = "/api/v1"

app.include_router(auth.router, prefix=f"{API_PREFIX}/auth", tags=["Authentication"])
app.include_router(projects.router, prefix=f"{API_PREFIX}/projects", tags=["Projects"])
app.include_router(datasets.router, prefix=f"{API_PREFIX}/datasets", tags=["Datasets"])
app.include_router(agents.router, prefix=f"{API_PREFIX}/agents", tags=["AI Agents"])
app.include_router(insights.router, prefix=f"{API_PREFIX}/insights", tags=["Insights"])
app.include_router(ml.router, prefix=f"{API_PREFIX}/ml", tags=["AutoML"])
app.include_router(forecasting.router, prefix=f"{API_PREFIX}/forecasting", tags=["Forecasting"])
app.include_router(anomalies.router, prefix=f"{API_PREFIX}/anomalies", tags=["Anomaly Detection"])
app.include_router(chat.router, prefix=f"{API_PREFIX}/chat", tags=["AI Chat"])
app.include_router(reports.router, prefix=f"{API_PREFIX}/reports", tags=["Reports"])
app.include_router(whatif.router, prefix=f"{API_PREFIX}/whatif", tags=["What-If Simulator"])
app.include_router(risk.router, prefix=f"{API_PREFIX}/risk", tags=["Risk Radar"])
app.include_router(health_score.router, prefix=f"{API_PREFIX}/health-score", tags=["Data Health"])


@app.get("/", tags=["Root"])
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "tagline": "An Autonomous Business Intelligence Platform",
        "docs": "/api/docs",
        "status": "operational",
    }


@app.get("/api/ping", tags=["Root"])
async def ping():
    return {"ping": "pong", "timestamp": time.time()}
