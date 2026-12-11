"""Production WSGI entry point for Gunicorn (1 worker, threaded Socket.IO)."""

from __future__ import annotations

import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from app import create_app

app = create_app()
