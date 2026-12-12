"""Every tunable number lives here. Each field can be overridden by the env var of the same
name in upper case (e.g. DAILY_POOL_SIZE=6). Values are parsed as JSON when possible, so
lists work too: RISK_APP_CATEGORIES='["social","video"]'. Served to clients at GET /api/config.
"""

import json
import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from pydantic import BaseModel

# Local: loads .env. On Azure: values come from App Service environment variables
# (load_dotenv does not override variables that are already set).
load_dotenv()


class Settings(BaseModel):
    # Daily quests (guide 3.2). Placeholders, see open decision 1.
    daily_pool_size: int = 8
    offered_task_count: int = 3
    required_tasks_per_day: int = 1
    # Cap on personal (daily + comfort_zone) completions per day; co-op quests never count.
    # Defaults to offered_task_count (decided). Set MAX_TASKS_PER_DAY=null for no cap.
    max_tasks_per_day: int | None = None
    base_task_points: int = 10
    comfort_zone_bonus_points: int = 20
    milestone_options_days: list[int] = [15, 30]

    # Geofence + anticheat (guide 3.4)
    geofence_radius_m: int = 100
    min_dwell_seconds: int = 300
    max_speed_kmh_visit: float = 150  # any transport is fine, this only catches teleports
    max_speed_kmh_walk: float = 9
    max_speed_kmh_run: float = 25
    max_speed_kmh_cycle: float = 45

    # Screen-time risk moments (guide 3.5)
    risk_continuous_minutes: int = 20
    risk_daily_minutes: int = 120
    risk_cooldown_minutes: int = 60
    risk_app_categories: list[str] = ["social", "video"]


def _parse(raw: str):
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def load_settings() -> Settings:
    overrides = {
        name: _parse(os.environ[name.upper()])
        for name in Settings.model_fields
        if os.environ.get(name.upper())
    }
    s = Settings(**overrides)  # a bad value fails at startup, not mid-demo
    if "max_tasks_per_day" not in overrides:
        s.max_tasks_per_day = s.offered_task_count
    return s


settings = load_settings()

# Deployment config, not served to clients. On Azure the app runs from /tmp (wiped on
# restart), so default to persistent /home when we detect App Service.
DB_PATH = os.getenv("DB_PATH") or (
    "/home/data/wellbeing.db" if os.getenv("WEBSITE_SITE_NAME") else "wellbeing.db"
)

# Quest days, streaks and milestones use calendar days in this zone.
TZ = ZoneInfo("Europe/Bucharest")
