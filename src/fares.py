"""Deterministic GM pass rules, verified against official sources on 16 October 2026.

Sources, scope and update notes: docs/FARE_RULES.md. No provider quotes or AI calls.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Optional
from zoneinfo import ZoneInfo

from src.contracts import RouteOption, TravelPassType as Pass

PASS_LABELS = {
    Pass.OLDER_PERSON: "Older person's travel pass",
    Pass.DISABLED_PERSON: "Disabled person's travel pass",
    Pass.DISABLED_PLUS: "Disabled Plus / Travel Plus pass",
    Pass.TRAVEL_PLUS: "Travel Plus / Disabled Plus pass",
    Pass.TRAVEL_VOUCHERS: "Travel Vouchers",
    Pass.SENIOR_RAILCARD: "Senior Railcard",
    Pass.NONE: "No travel pass",
}
# England and Wales dates from GOV.UK; unknown years are not silently assumed.
PUBLIC_HOLIDAYS = {
    2026: {date(2026, m, d) for m, d in ((1, 1), (4, 3), (4, 6), (5, 4), (5, 25), (8, 31), (12, 25), (12, 28))},
    2027: {date(2027, m, d) for m, d in ((1, 1), (3, 26), (3, 29), (5, 3), (5, 31), (8, 30), (12, 27), (12, 28))},
}


@dataclass(frozen=True)
class FareResult:
    applicable: bool
    message: str
    detail: str
    fare_pence: Optional[int] = None
    is_free: bool = False
    addon_required: bool = False
    fare_unverified: bool = True
    discounted: bool = False


def journey_modes(route: RouteOption) -> set:
    if route.fare_service == "ring_and_ride":
        return {"ring_and_ride"}
    aliases = {"bus": "bus", "tram": "tram", "metrolink": "tram", "train": "rail", "rail": "rail"}
    modes = {aliases.get(step.mode, "unknown") for step in route.steps if step.mode not in ("walk", "wheel")}
    service_mode = {"bee_bus": "bus", "metrolink": "tram", "rail": "rail"}.get(route.fare_service)
    if service_mode:
        modes.add(service_mode)
    return modes


def relevant_passes(route: RouteOption) -> tuple:
    modes = journey_modes(route)
    if modes == {"ring_and_ride"}:
        return (Pass.OLDER_PERSON, Pass.DISABLED_PERSON, Pass.TRAVEL_PLUS, Pass.TRAVEL_VOUCHERS, Pass.NONE)
    if not modes or not modes <= {"bus", "tram", "rail"}:
        return (Pass.NONE,)
    choices = [Pass.OLDER_PERSON, Pass.DISABLED_PERSON, Pass.DISABLED_PLUS]
    if "rail" in modes:
        choices.append(Pass.SENIOR_RAILCARD)
    return tuple(choices + [Pass.NONE])


def off_peak(when: datetime) -> Optional[bool]:
    if when.weekday() >= 5 or when.time() >= time(9, 30):
        return True
    holidays = PUBLIC_HOLIDAYS.get(when.year)
    return when.date() in holidays if holidays is not None else None


def get_fare_for_journey(route: RouteOption, travel_pass: Pass, journey_datetime: datetime,
                         has_tram_train_addon: bool = False) -> FareResult:
    """Evaluate one journey departure; naive datetimes mean Europe/London local time.

    Applicability describes the pass/service rule, not a person's registration or
    eligibility. Unknown scope, fares or holiday years never produce a free quote.
    """
    when = journey_datetime
    if when.tzinfo is not None:
        when = when.astimezone(ZoneInfo("Europe/London"))
    modes = journey_modes(route)
    unknown = FareResult(False, "Check the fare before you travel", "Check with Bee Network before booking.")
    if route.within_greater_manchester is not True or not modes or not modes <= {"bus", "tram", "rail", "ring_and_ride"}:
        return unknown
    if when.date() < date(2026, 3, 1):
        return unknown  # Historic trial periods are outside this prototype's rules.
    if modes == {"ring_and_ride"}:
        if when.year not in PUBLIC_HOLIDAYS:
            return unknown
        if when.date() in PUBLIC_HOLIDAYS.get(when.year, set()):
            return FareResult(False, "No Ring & Ride service on this date", "Ring & Ride does not run on public holidays.")
        if when.weekday() < 5 and when.time() < time(9, 30):
            return FareResult(True, "Fare may be different before 9:30am — check with Bee Network when booking",
                              "The early fare has not been verified.")
        fares = {Pass.OLDER_PERSON: 160, Pass.DISABLED_PERSON: 160, Pass.TRAVEL_PLUS: 110,
                 Pass.DISABLED_PLUS: 110, Pass.TRAVEL_VOUCHERS: 210}
        price = fares.get(travel_pass)
        if price is None:
            return unknown
        return FareResult(True, f"Your fare: £{price / 100:.2f}",
                          "Have your travel vouchers ready when you board." if travel_pass == Pass.TRAVEL_VOUCHERS
                          else "Have your travel pass ready when you board.",
                          fare_pence=price, fare_unverified=False)
    # Community transport is never treated as an ordinary free bus leg.
    if not modes <= {"bus", "tram", "rail"}:
        return unknown
    if travel_pass == Pass.SENIOR_RAILCARD:
        if "rail" not in modes:
            return FareResult(False, "This Railcard is for train travel", "Choose another pass for this journey.")
        return FareResult(True, "Discounted rail ticket needed",
                          "Show your Senior Railcard with your rail ticket. Check the ticket price and any other fares before travel.",
                          discounted=True)
    if travel_pass not in (Pass.OLDER_PERSON, Pass.DISABLED_PERSON, Pass.DISABLED_PLUS, Pass.TRAVEL_PLUS):
        return unknown
    rail_or_tram = bool(modes & {"tram", "rail"})
    if travel_pass == Pass.OLDER_PERSON and rail_or_tram and not has_tram_train_addon:
        return FareResult(False, "Tram or train ticket needed", "Your pass needs the valid £10 yearly tram and train add-on.",
                          addon_required=True)
    plus = travel_pass in (Pass.DISABLED_PLUS, Pass.TRAVEL_PLUS)
    if rail_or_tram and not plus:
        eligible_time = off_peak(when)
        if eligible_time is None:
            return unknown
        if not eligible_time:
            return FareResult(False, "Tram or train ticket needed", "Your pass does not cover this early tram or train journey.")
    if not rail_or_tram:
        return FareResult(True, "Your bus journey is free", "Use your travel pass when you board.",
                          fare_pence=0, is_free=True, fare_unverified=False)
    return FareResult(True, "Covered by your travel pass", "Touch in and touch out with your pass where readers are provided.",
                      fare_pence=0, is_free=True, fare_unverified=False)
