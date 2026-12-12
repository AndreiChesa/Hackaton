"""Plain, everyday activities shared by the suggestions fallback and the weekly-review plans."""

from typing import NamedTuple


class Activity(NamedTuple):
    title: str  # as a person writes it in a to-do list
    minutes: int
    action: str  # the same activity in the first person, for an if-then plan


# Need no phone, money or special place.
GENERIC_ACTIVITIES = [
    Activity("Go for a walk", 15, "I go for a walk"),
    Activity("Read 10 pages", 15, "I read 10 pages"),
    Activity("Stretch", 10, "I stretch"),
]
