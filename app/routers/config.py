from fastapi import APIRouter

from app.config import Settings, settings

router = APIRouter(tags=["config"])


@router.get("/config", response_model=Settings)
def get_config():
    return settings
