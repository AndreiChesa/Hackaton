from fastapi import HTTPException


def app_error(status: int, code: str, message: str) -> HTTPException:
    """docs/api.md error shape: {"detail": {"code": ..., "message": <Romanian>}}."""
    return HTTPException(status_code=status, detail={"code": code, "message": message})
