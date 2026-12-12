from fastapi import APIRouter, Depends

from app.auth import current_user
from app.config import settings
from app.errors import app_error
from app.models import KeyLocation, OnboardingIn, User, UserRef
from app.quests import CATALOG, INTERESTS, local_today, progress
from app.storage import storage

router = APIRouter(tags=["profile"])

LOCATION_TYPES = {t["id"] for t in CATALOG["location_types"]}


def user_view(user: dict) -> User:
    profile = storage.get_profile(user["id"])
    streak, milestone = progress(storage, user, local_today())
    return User(
        id=user["id"],
        display_name=user["display_name"],
        onboarded=bool(user["milestone_days"]),
        interests=[INTERESTS[i] for i in profile["interest_ids"] if i in INTERESTS],
        key_locations=[KeyLocation(**{**k, "id": f"loc_{k['id']}"}) for k in profile["key_locations"]],
        milestone=milestone,
        streak=streak,
        points=storage.total_points(user["id"]),
        mode=user["mode"],
    )


@router.get("/users", response_model=dict[str, list[UserRef]])
def list_users():
    return {"users": storage.list_users()}


@router.get("/onboarding/options")
def onboarding_options():
    return {"interests": CATALOG["interests"], "location_types": CATALOG["location_types"]}


@router.get("/me", response_model=User)
def me(user: dict = Depends(current_user)):
    return user_view(user)


@router.put("/me/onboarding", response_model=User)
def onboarding(body: OnboardingIn, user: dict = Depends(current_user)):
    if (any(i not in INTERESTS for i in body.interest_ids)
            or any(k.type not in LOCATION_TYPES for k in body.key_locations)
            or body.milestone_days not in settings.milestone_options_days):
        raise app_error(400, "invalid_choice", "Una dintre alegeri nu e în listă. Mai încearcă o dată.")
    locations = [{**k.model_dump(), "radius_m": k.radius_m or settings.geofence_radius_m} for k in body.key_locations]
    storage.save_profile(user["id"], body.display_name, list(dict.fromkeys(body.interest_ids)), locations,
                         body.milestone_days, local_today().isoformat())
    return user_view(storage.get_user(user["id"]))
