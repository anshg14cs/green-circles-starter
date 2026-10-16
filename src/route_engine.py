"""Deterministic preference ranking of fictional journeys, not live route planning.

First reject missing required access features. Lower scores then win:
  duration + (6 * walking minutes if requested) + (20 * changes if requested).
Ties prefer fewer changes, less walking, shorter duration, then route id.
Thus walking alone chooses Low-walking; changes (including both preferences)
choose Simple; access-only chooses Simple; no preferences chooses Fast.
Origin/destination are displayed by the app, but no real connection or timetable
between them is inferred. Bookable transport is a separate demonstration choice.
"""

from dataclasses import replace
from math import inf, isfinite
from typing import Optional

from src.contracts import JourneyStep, RouteOption, TravelPreferences, TravelRequest

WALKING_WEIGHT = 6
CHANGE_WEIGHT = 20


def _simple_route() -> RouteOption:
    return RouteOption(
        id="demo-simple", name="Simple route — sample", duration_minutes=30,
        walking_minutes=5, changes=0, accessible=True, bookable=False,
        fare_service="bee_bus", within_greater_manchester=True,
        step_free=True, wheelchair_accessible=True,
        steps=[
            JourneyStep("Walk or wheel to the bus stop.", "walk", "Example bus stop"),
            JourneyStep("Board the bus.", "bus", "Example bus stop"),
            JourneyStep("Stay on the bus until your destination stop.", "bus", "Example midway stop"),
            JourneyStep("Your stop is next. Get ready to leave the bus.", "bus", "Example destination stop"),
            JourneyStep("This is your stop. Please get off here.",
                        "bus", "Example destination stop"),
        ],
    )


def get_candidate_routes(request: TravelRequest) -> list[RouteOption]:
    """Fresh sample alternatives for this request; no real transport facts claimed."""
    simple = _simple_route()
    fast = RouteOption(
        id="demo-fast", name="Fast route — sample", duration_minutes=24,
        walking_minutes=10, changes=1, accessible=False, bookable=False,
        fare_service="bee_bus", within_greater_manchester=True,
        step_free=False, wheelchair_accessible=False,
        steps=[
            JourneyStep("Walk to the bus stop. This section includes steps.", "walk", "Example stepped bus stop"),
            JourneyStep("Board the first bus.", "bus", "Example stepped bus stop"),
            JourneyStep("Leave the first bus at the change stop.", "bus", "Example change stop"),
            JourneyStep("Board the second bus.", "bus", "Example change stop"),
            *[replace(step) for step in simple.steps[2:]],
        ],
    )
    low_walking = RouteOption(
        id="demo-low-walking", name="Low-walking route — sample", duration_minutes=34,
        walking_minutes=2, changes=1, accessible=True, bookable=False,
        fare_service="bee_bus", within_greater_manchester=True,
        step_free=True, wheelchair_accessible=True,
        steps=[
            JourneyStep("Walk or wheel to the nearby bus stop.", "walk", "Example bus stop"),
            JourneyStep("Board the first bus.", "bus", "Example bus stop"),
            JourneyStep("Leave the first bus at the step-free change stop.", "bus", "Example step-free change stop"),
            JourneyStep("Board the second bus.", "bus", "Example step-free change stop"),
            *[replace(step) for step in simple.steps[2:]],
        ],
    )
    return [fast, simple, low_walking]


def score_route(route: RouteOption, preferences: TravelPreferences) -> float:
    """Infinity means rejected: no duration or comfort benefit overrides access."""
    if preferences.step_free and not route.step_free:
        return inf
    if preferences.wheelchair_accessible and not route.wheelchair_accessible:
        return inf
    return (route.duration_minutes
            + (WALKING_WEIGHT * route.walking_minutes if preferences.minimise_walking else 0)
            + (CHANGE_WEIGHT * route.changes if preferences.minimise_changes else 0))


def select_best_route(request: TravelRequest) -> Optional[RouteOption]:
    candidates = [route for route in get_candidate_routes(request)
                  if not route.bookable and isfinite(score_route(route, request.preferences))]
    return min(candidates, key=lambda route: (score_route(route, request.preferences), route.changes,
                                              route.walking_minutes, route.duration_minutes, route.id), default=None)


def get_bookable_demo_route() -> RouteOption:
    """Preserve the original minibus demo, outside ordinary route ranking."""
    return replace(_simple_route(), id="demo-minibus", name="Example accessible minibus", bookable=True,
                   booking_type="prototype_request", fare_service="ring_and_ride")


def recommendation_reason(route: RouteOption, preferences: TravelPreferences) -> str:
    if route.bookable:
        return ""
    reasons = [label for enabled, label in (
        (preferences.minimise_walking, "less walking"), (preferences.minimise_changes, "fewer changes"),
        (preferences.step_free, "step-free access"), (preferences.wheelchair_accessible, "wheelchair access"),
    ) if enabled]
    if not reasons:
        return ""
    return "Recommended for " + (", ".join(reasons[:-1]) + " and " + reasons[-1] if len(reasons) > 1 else reasons[0]) + "."
