from dataclasses import replace
from itertools import product
from math import isinf
from unittest.mock import patch

import pytest

from src.contracts import JourneyStep, RouteOption, TravelPreferences, TravelRequest
from src.route_engine import (get_bookable_demo_route, get_candidate_routes, recommendation_reason,
                              score_route, select_best_route)


def request(walking=False, changes=False, step_free=False, wheelchair=False):
    return TravelRequest("Stockport Interchange", "Example destination",
                         TravelPreferences(walking, changes, step_free, wheelchair))


@pytest.mark.parametrize("walking,changes,step_free,wheelchair", list(product((False, True), repeat=4)))
def test_all_sixteen_preference_combinations(walking, changes, step_free, wheelchair):
    travel = request(walking, changes, step_free, wheelchair)
    route = select_best_route(travel)
    expected = ("demo-simple" if changes else "demo-low-walking" if walking else
                "demo-simple" if step_free or wheelchair else "demo-fast")
    assert route.id == expected
    assert not route.bookable
    if step_free:
        assert route.step_free
    if wheelchair:
        assert route.wheelchair_accessible
    assert all(isinstance(step, JourneyStep) and step.instruction.strip() for step in route.steps)
    assert route.steps[0].mode == "walk"
    assert route.steps[-1].stop == "Example destination stop"


def test_catalogue_characteristics_are_explicit():
    candidates = get_candidate_routes(request())
    assert [(r.duration_minutes, r.walking_minutes, r.changes, r.step_free, r.wheelchair_accessible)
            for r in candidates] == [(24, 10, 1, False, False), (30, 5, 0, True, True), (34, 2, 1, True, True)]
    assert all("sample" in r.name and not r.bookable for r in candidates)


def test_guidance_uses_plain_travel_instructions_for_all_routes():
    for route in [*get_candidate_routes(request()), get_bookable_demo_route()]:
        for step in route.steps:
            assert not any(word in step.instruction.lower() for word in ("example", "demo"))
        assert route.steps[-1].instruction == "This is your stop. Please get off here."


@pytest.mark.parametrize("step_free,wheelchair", [(True, False), (False, True), (True, True)])
def test_access_requirements_cannot_be_outweighed_by_a_fast_route(step_free, wheelchair):
    fast = replace(get_candidate_routes(request())[0], duration_minutes=0, walking_minutes=0, changes=0)
    assert isinf(score_route(fast, request(True, True, step_free, wheelchair).preferences))


def test_access_fields_are_checked_independently():
    simple = get_candidate_routes(request())[1]
    assert isinf(score_route(replace(simple, step_free=False), request(step_free=True).preferences))
    assert isinf(score_route(replace(simple, wheelchair_accessible=False), request(wheelchair=True).preferences))


def test_no_compatible_route_does_not_fall_back_to_an_inaccessible_route():
    fast = get_candidate_routes(request())[0]
    with patch("src.route_engine.get_candidate_routes", return_value=[fast]):
        assert select_best_route(request(step_free=True)) is None
    with patch("src.route_engine.get_candidate_routes", return_value=[]):
        assert select_best_route(request()) is None


def test_ties_are_independent_of_candidate_order():
    simple = get_candidate_routes(request())[1]
    a, b = replace(simple, id="a"), replace(simple, id="b")
    for candidates in ([a, b], [b, a]):
        with patch("src.route_engine.get_candidate_routes", return_value=candidates):
            assert select_best_route(request()).id == "a"


def test_catalogue_and_steps_do_not_leak_mutations():
    candidates = get_candidate_routes(request())
    candidates[0].steps[-1].instruction = "Changed by test"
    assert candidates[1].steps[-1].instruction != "Changed by test"
    assert get_candidate_routes(request())[0].steps[-1].instruction != "Changed by test"


def test_minibus_is_separate_and_keeps_existing_booking_metadata():
    minibus = get_bookable_demo_route()
    assert minibus.id == "demo-minibus" and minibus.bookable
    assert minibus.booking_type == "prototype_request" and minibus.fare_service == "ring_and_ride"
    assert minibus.step_free and minibus.wheelchair_accessible
    assert (minibus.duration_minutes, minibus.walking_minutes, minibus.changes) == (30, 5, 0)
    assert len(minibus.steps) == 5
    assert minibus.id not in {route.id for route in get_candidate_routes(request())}
    with patch("src.route_engine.get_candidate_routes", return_value=[minibus]):
        assert select_best_route(request()) is None


def test_route_construction_remains_backwards_compatible():
    legacy = RouteOption("legacy", "Legacy", 10, 1, 0, True, False)
    assert not legacy.step_free and not legacy.wheelchair_accessible


def test_recommendation_explains_preferences_without_showing_scoring():
    walking = request(walking=True)
    assert recommendation_reason(select_best_route(walking), walking.preferences) == "Recommended for less walking."
    assert recommendation_reason(select_best_route(request()), request().preferences) == ""
    assert recommendation_reason(get_bookable_demo_route(), walking.preferences) == ""
