"""
Centralized logging configuration for the inspection platform.
Sets up console + file handlers with structured formatting.

Log files:
    - system.log    — all backend activity
    - inspection.log — inspection state changes
    - connection.log — Jetson connectivity events
"""

import logging
import os
from pathlib import Path

from backend.config.settings import LOGS_DIR


def setup_logging(level: str = "INFO", file_logging: bool = True):
    """Configure the root logger with console and optional file handlers."""
    log_level = getattr(logging, level.upper(), logging.INFO)

    root = logging.getLogger()
    root.setLevel(log_level)
    root.handlers.clear()

    # ── Console handler ─────────────────────────────────────────
    console = logging.StreamHandler()
    console.setLevel(log_level)
    console.setFormatter(logging.Formatter(
        "%(asctime)s │ %(name)-32s │ %(levelname)-7s │ %(message)s",
        datefmt="%H:%M:%S",
    ))
    root.addHandler(console)

    # ── File handlers ───────────────────────────────────────────
    if file_logging:
        os.makedirs(LOGS_DIR, exist_ok=True)

        # System log
        system_handler = logging.FileHandler(
            LOGS_DIR / "system.log", encoding="utf-8"
        )
        system_handler.setLevel(log_level)
        system_handler.setFormatter(logging.Formatter(
            "%(asctime)s │ %(name)s │ %(levelname)s │ %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        root.addHandler(system_handler)

        # Inspection log
        insp_handler = logging.FileHandler(
            LOGS_DIR / "inspection.log", encoding="utf-8"
        )
        insp_handler.setLevel(logging.DEBUG)
        insp_handler.addFilter(logging.Filter("backend.inspection"))
        insp_handler.setFormatter(logging.Formatter(
            "%(asctime)s │ %(levelname)s │ %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        root.addHandler(insp_handler)

        # Connection log
        conn_handler = logging.FileHandler(
            LOGS_DIR / "connection.log", encoding="utf-8"
        )
        conn_handler.setLevel(logging.DEBUG)
        conn_handler.addFilter(logging.Filter("backend.communication"))
        conn_handler.setFormatter(logging.Formatter(
            "%(asctime)s │ %(levelname)s │ %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        root.addHandler(conn_handler)

    logging.getLogger("backend").info(
        "Logging configured — level=%s, file_logging=%s", level, file_logging
    )
