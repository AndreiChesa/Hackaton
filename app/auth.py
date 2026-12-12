import os
import secrets

from fastapi import Header, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.errors import app_error
from app.storage import storage

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    expected = os.getenv("API_KEY")
    # Compare bytes: compare_digest raises on non-ASCII str, which would turn a bad key into a 500.
    if not expected or not api_key or not secrets.compare_digest(api_key.encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return api_key


def current_user(x_user_id: str | None = Header(default=None)) -> dict:
    """Demo-only identification via X-User-Id; no per-user auth (decided)."""
    user = storage.get_user(x_user_id) if x_user_id else None
    if user is None:
        raise app_error(400, "unknown_user", "Nu am găsit acest utilizator. Alege unul din lista demo.")
    return user
