from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Query

from app.auth import current_user
from app.config import TZ, settings
from app.errors import app_error
from app.models import DailyQuests, Mission, MissionProgress, MissionStatus, SelectIn
from app.quests import complete, local_today, progress, require_onboarded, to_mission, todays_missions
from app.storage import storage

router = APIRouter(tags=["quests"])

NOT_FOUND = ("mission_not_found", "Nu am găsit misiunea asta.")


def daily_view(user: dict, day: date) -> DailyQuests:
    require_onboarded(user)
    missions = todays_missions(storage, user, day)
    streak, _ = progress(storage, user, day)
    return DailyQuests(
        date=day,
        missions=[to_mission(m) for m in missions],
        required_per_day=settings.required_tasks_per_day,
        max_per_day=settings.max_tasks_per_day,
        completed_today=storage.count_personal_completed(user["id"], day.isoformat()),
        streak=streak,
    )


@router.get("/quests/today", response_model=DailyQuests)
def quests_today(user: dict = Depends(current_user)):
    return daily_view(user, local_today())


@router.post("/quests/today/select", response_model=DailyQuests)
def select_quest(body: SelectIn, user: dict = Depends(current_user)):
    day = local_today()
    require_onboarded(user)
    todays_missions(storage, user, day)  # make sure today's offer exists
    mission = storage.get_mission(user["id"], body.mission_id)
    if mission is None:
        raise app_error(404, *NOT_FOUND)
    if (mission["type"] == "coop" or mission["date"] != day.isoformat()
            or not storage.set_status(mission["id"], "offered", "active")):
        raise app_error(409, "mission_not_offered", "Misiunea asta nu mai poate fi aleasă azi.")
    return daily_view(user, day)


@router.get("/missions", response_model=dict[str, list[Mission]])
def list_missions(status: list[MissionStatus] = Query(default=["offered", "active"]),
                  user: dict = Depends(current_user)):
    day = local_today()
    if user["milestone_days"]:
        todays_missions(storage, user, day)  # the map may open before the quests screen
    rows = storage.list_missions(user["id"], day.isoformat(), status, include_coop=True)
    return {"missions": [to_mission(r) for r in rows]}


@router.post("/missions/{mission_id}/complete", response_model=MissionProgress)
def complete_mission(mission_id: str, user: dict = Depends(current_user)):
    """Non-physical tasks only. GPS tasks complete through location events (phase 2)."""
    mission = storage.get_mission(user["id"], mission_id)
    if mission is None:
        raise app_error(404, *NOT_FOUND)
    if mission["verification"] == "gps":
        raise app_error(409, "gps_required", "Misiunea asta se bifează singură când ajungi la locație.")
    now = datetime.now(timezone.utc)
    if mission["status"] == "completed":
        raise app_error(409, "mission_not_active", "Ai bifat deja misiunea asta. Bravo!")
    if mission["status"] != "active" or (
            mission["type"] != "coop" and mission["date"] != now.astimezone(TZ).date().isoformat()):
        raise app_error(409, "mission_not_active", "Alege mai întâi misiunea dintre cele de azi, apoi o poți bifa.")
    return complete(storage, user, mission, now)
