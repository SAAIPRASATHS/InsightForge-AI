"""
InsightForge AI — Logging Configuration
Structured logging using Loguru with file rotation.
"""

import sys
from loguru import logger
from core.config import settings


def setup_logging() -> None:
    """Configure Loguru for structured, level-based logging."""
    logger.remove()

    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    # ─── Console Handler ──────────────────────────────────────────────────────
    logger.add(
        sys.stderr,
        format=log_format,
        level="DEBUG" if settings.DEBUG else "INFO",
        colorize=True,
    )

    # ─── File Handler (Rotating) ──────────────────────────────────────────────
    logger.add(
        "./logs/insightforge_{time:YYYY-MM-DD}.log",
        format=log_format,
        level="INFO",
        rotation="1 day",
        retention="30 days",
        compression="zip",
        enqueue=True,
    )

    # ─── Error File Handler ───────────────────────────────────────────────────
    logger.add(
        "./logs/errors_{time:YYYY-MM-DD}.log",
        format=log_format,
        level="ERROR",
        rotation="1 week",
        retention="90 days",
        compression="zip",
        enqueue=True,
    )

    logger.info(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} — Logging initialized.")
