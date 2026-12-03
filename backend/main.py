"""ASGI entrypoint exposing the FastAPI application at backend/main.py for Vercel."""

from app.main import app  # noqa: F401
