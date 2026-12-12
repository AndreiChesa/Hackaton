"""Shared API models (docs/api.md, "Shared models")."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

MissionStatus = Literal["offered", "active", "completed"]


class UserRef(BaseModel):
    id: str
    display_name: str


class Interest(BaseModel):
    id: str
    label: str
    location_type: str | None


class KeyLocationIn(BaseModel):
    type: str
    name: str = Field(min_length=1, max_length=80)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius_m: int | None = Field(default=None, ge=10, le=2000)


class KeyLocation(KeyLocationIn):
    id: str
    radius_m: int


class Place(BaseModel):
    name: str
    lat: float
    lon: float


class Mission(BaseModel):
    id: str
    type: Literal["daily", "comfort_zone", "coop"]
    status: MissionStatus
    title: str
    description: str
    interest_id: str | None
    activity: Literal["visit", "walk", "run", "cycle"]
    verification: Literal["gps", "self_report"]
    location: Place | None
    radius_m: int | None
    min_dwell_seconds: int | None
    points: int
    date: date | None
    from_user: UserRef | None = None
    created_at: datetime
    completed_at: datetime | None


class Streak(BaseModel):
    current_days: int
    best_days: int
    total_active_days: int
    last_active_date: date | None
    paused: bool


class Milestone(BaseModel):
    target_days: int
    completed_days: int
    started_on: date
    reached: bool


class User(BaseModel):
    id: str
    display_name: str
    onboarded: bool
    interests: list[Interest]
    key_locations: list[KeyLocation]
    milestone: Milestone | None
    streak: Streak
    points: int
    mode: Literal["real", "demo"]


class OnboardingIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    interest_ids: list[str] = Field(min_length=1, max_length=20)
    key_locations: list[KeyLocationIn] = Field(default=[], max_length=20)
    milestone_days: int


class SelectIn(BaseModel):
    mission_id: str


class DailyQuests(BaseModel):
    date: date
    missions: list[Mission]
    required_per_day: int
    max_per_day: int | None
    completed_today: int
    streak: Streak


class Reason(BaseModel):
    code: str
    message: str


class MissionProgress(BaseModel):
    mission_id: str
    status: Literal["outside", "dwelling", "completed", "rejected"]
    dwell_seconds: int = 0
    required_dwell_seconds: int = 0
    reason: Reason | None = None
    points_awarded: int = 0
    streak: Streak | None = None
    milestone: Milestone | None = None
    friendship: dict | None = None  # Friendship model arrives in phase 3
