"""Daily quest game logic: generator, completion bookkeeping, streak and milestone."""

import json
import random
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from app.config import TZ, settings
from app.errors import app_error
from app.models import Milestone, Mission, MissionProgress, Place, Reason, Streak
from app.storage import Storage

# Interests, location types and task templates: data, not code (open decision 4).
CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
INTERESTS = {i["id"]: i for i in CATALOG["interests"]}
ALL_STATUSES = ["offered", "active", "completed"]


def local_today() -> date:
    return datetime.now(TZ).date()


def iso_utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _location_type(task: dict) -> str | None:
    return INTERESTS[task["interest"]]["location_type"] if task["interest"] else None


def build_pool(user_id: str, day: date, interest_ids: list[str], key_locations: list[dict]) -> list[dict]:
    """Up to daily_pool_size missions, deterministic per (user, day). Item 0 is the only
    comfort-zone task, so the first offered_task_count items are the offer."""
    rng = random.Random(f"{user_id}:{day.isoformat()}")
    places: dict[str, list[dict]] = {}
    for loc in key_locations:
        places.setdefault(loc["type"], []).append(loc)
    eligible = [
        t for t in CATALOG["tasks"]
        if (t["interest"] is None or t["interest"] in interest_ids)
        and (t["verification"] == "self_report" or _location_type(t) in places)
    ]
    comfort = [t for t in eligible if t["comfort_zone"]]  # never empty: the catalog has generic ones
    normal = [t for t in eligible if not t["comfort_zone"]]
    picked = [rng.choice(comfort)] + rng.sample(normal, min(settings.daily_pool_size - 1, len(normal)))

    missions = []
    for i, t in enumerate(picked):
        place = rng.choice(places[_location_type(t)]) if t["verification"] == "gps" else None
        missions.append({
            "id": f"m_{day:%Y%m%d}_{user_id}_{i}",
            "user_id": user_id,
            "type": "comfort_zone" if t["comfort_zone"] else "daily",
            "status": "offered",
            "title": t["title"],
            "description": t["description"],
            "interest_id": t["interest"],
            "activity": t["activity"],
            "verification": t["verification"],
            "location_name": place and place["name"],
            "lat": place and place["lat"],
            "lon": place and place["lon"],
            "radius_m": place and place["radius_m"],
            "min_dwell_seconds": settings.min_dwell_seconds if place else None,
            "points": settings.base_task_points + (settings.comfort_zone_bonus_points if t["comfort_zone"] else 0),
            "date": day.isoformat(),
            "created_at": iso_utc(datetime.now(timezone.utc)),
        })
    return missions


def require_onboarded(user: dict) -> None:
    if not user["milestone_days"]:
        raise app_error(409, "not_onboarded", "Spune-ne mai întâi ce îți place, ca să-ți pregătim misiunile.")


def todays_missions(storage: Storage, user: dict, day: date) -> list[dict]:
    """Today's offer, generated and stored on the first call of the day."""
    missions = storage.list_missions(user["id"], day.isoformat(), ALL_STATUSES, include_coop=False)
    if not missions:
        profile = storage.get_profile(user["id"])
        pool = build_pool(user["id"], day, profile["interest_ids"], profile["key_locations"])
        storage.add_missions(pool[: settings.offered_task_count])
        missions = storage.list_missions(user["id"], day.isoformat(), ALL_STATUSES, include_coop=False)
    return missions


def to_mission(row: dict) -> Mission:
    place = Place(name=row["location_name"], lat=row["lat"], lon=row["lon"]) if row["lat"] is not None else None
    return Mission.model_validate({**row, "location": place})


def compute_streak(active_days: list[date], today: date) -> Streak:
    """Decided rule: a missed day pauses the streak. It neither breaks it nor adds to it,
    so the streak is the number of active days and never goes down."""
    last = max(active_days, default=None)
    n = len(active_days)
    paused = last is not None and last < today - timedelta(days=1)
    return Streak(current_days=n, best_days=n, total_active_days=n, last_active_date=last, paused=paused)


def compute_milestone(user: dict, active_days: list[date]) -> Milestone | None:
    if not user["milestone_days"]:
        return None
    start = date.fromisoformat(user["milestone_started_on"])
    done = sum(d >= start for d in active_days)
    return Milestone(target_days=user["milestone_days"], completed_days=done, started_on=start,
                     reached=done >= user["milestone_days"])


def progress(storage: Storage, user: dict, today: date) -> tuple[Streak, Milestone | None]:
    days = [date.fromisoformat(d) for d in storage.active_days(user["id"], settings.required_tasks_per_day)]
    return compute_streak(days, today), compute_milestone(user, days)


# shortcut: process-local lock makes cap check + write atomic; fine for our single uvicorn
# process, use a DB transaction if we ever run several workers or instances.
_complete_lock = threading.Lock()


def complete(storage: Storage, user: dict, mission: dict, now: datetime) -> MissionProgress:
    """Shared completion bookkeeping: self-report now, geofence (phase 2), demo arrival (phase 5)."""
    day = now.astimezone(TZ).date()
    cap = settings.max_tasks_per_day
    with _complete_lock:
        if (mission["type"] != "coop" and cap is not None
                and storage.count_personal_completed(user["id"], day.isoformat()) >= cap):
            return MissionProgress(mission_id=mission["id"], status="rejected", reason=Reason(
                code="daily_limit_reached",
                message="Ai făcut azi tot ce ți-ai propus. Bravo! Mâine te așteaptă misiuni noi."))
        if not storage.mark_completed(mission["id"], iso_utc(now), day.isoformat()):
            raise app_error(409, "mission_not_active", "Misiunea asta nu mai e activă.")
    streak, milestone = progress(storage, user, day)
    return MissionProgress(mission_id=mission["id"], status="completed", points_awarded=mission["points"],
                           streak=streak, milestone=milestone)
