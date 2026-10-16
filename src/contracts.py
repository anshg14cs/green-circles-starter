"""Shared data contracts for the Stockport Transport Planner prototype."""

from dataclasses import dataclass, field
from datetime import date, time
from enum import Enum
from typing import List, Optional


@dataclass
class TravelPreferences:
    minimise_walking: bool
    minimise_changes: bool
    step_free: bool
    wheelchair_accessible: bool


@dataclass
class TravelRequest:
    origin: str
    destination: str
    preferences: TravelPreferences


@dataclass
class JourneyStep:
    instruction: str
    mode: str
    stop: Optional[str] = None


@dataclass
class RouteOption:
    id: str
    name: str
    duration_minutes: int
    walking_minutes: int
    changes: int
    accessible: bool
    bookable: bool
    booking_type: Optional[str] = None
    steps: List[JourneyStep] = field(default_factory=list)
    fare_service: Optional[str] = None
    within_greater_manchester: Optional[bool] = None
    step_free: bool = False
    wheelchair_accessible: bool = False


class TravelPassType(str, Enum):
    OLDER_PERSON = "older_person"
    DISABLED_PERSON = "disabled_person"
    DISABLED_PLUS = "disabled_plus"
    TRAVEL_PLUS = "travel_plus"
    TRAVEL_VOUCHERS = "travel_vouchers"
    SENIOR_RAILCARD = "senior_railcard"
    NONE = "none"


@dataclass
class BookingRequest:
    """An in-memory prototype request, never evidence of a provider reservation."""

    route_id: str
    origin: str
    destination: str
    travel_date: date
    travel_time: time
    accessibility_needs: TravelPreferences
    travel_pass: TravelPassType
    has_tram_train_addon: bool = False
    fare_pence: Optional[int] = None
    fare_unverified: bool = True
    booking_status: str = "ready_not_sent"
