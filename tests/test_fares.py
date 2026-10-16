from datetime import datetime, timezone

import pytest

from src.contracts import JourneyStep, RouteOption, TravelPassType as Pass
from src.fares import get_fare_for_journey, relevant_passes


def route(service, modes=None, within=True):
    mode = {"bee_bus": "bus", "metrolink": "tram", "rail": "train", "ring_and_ride": "bus"}[service]
    return RouteOption("test", "Sample journey", 30, 5, 0, True, service == "ring_and_ride",
                       steps=[JourneyStep("Example", item) for item in (modes or [mode])],
                       fare_service=service, within_greater_manchester=within)


@pytest.mark.parametrize("service,travel_pass,hour,addon,free,price", [
    ("bee_bus", Pass.OLDER_PERSON, 8, False, True, 0),  # A: no 09:30 bus restriction
    ("metrolink", Pass.OLDER_PERSON, 8, True, False, None),  # B
    ("metrolink", Pass.OLDER_PERSON, 10, True, True, 0),  # C
    ("ring_and_ride", Pass.OLDER_PERSON, 10, False, False, 160),  # D
    ("ring_and_ride", Pass.TRAVEL_PLUS, 10, False, False, 110),  # E
    ("ring_and_ride", Pass.DISABLED_PERSON, 10, False, False, 160),
    ("ring_and_ride", Pass.TRAVEL_VOUCHERS, 10, False, False, 210),
])
def test_required_fares(service, travel_pass, hour, addon, free, price):
    result = get_fare_for_journey(route(service), travel_pass, datetime(2026, 10, 19, hour, 30 if hour == 8 else 0), addon)
    assert result.is_free == free
    assert result.fare_pence == price
    assert result.fare_unverified == (price is None)


def test_early_ring_and_ride_is_not_priced():  # F
    result = get_fare_for_journey(route("ring_and_ride"), Pass.TRAVEL_PLUS, datetime(2026, 10, 19, 8, 30))
    assert result.fare_pence is None and result.fare_unverified and not result.is_free
    assert result.message == "Fare may be different before 9:30am — check with Bee Network when booking"


def test_older_pass_requires_addon_for_rail_and_tram():
    for service in ("rail", "metrolink"):
        result = get_fare_for_journey(route(service), Pass.OLDER_PERSON, datetime(2026, 10, 19, 10))
        assert result.addon_required and not result.is_free


@pytest.mark.parametrize("when,covered", [
    (datetime(2026, 10, 19, 9, 29), False),
    (datetime(2026, 10, 19, 9, 30), True),
    (datetime(2026, 10, 17, 8), True),  # Saturday
    (datetime(2026, 10, 18, 8), True),  # Sunday
    (datetime(2026, 5, 25, 8), True),  # Public holiday
    (datetime(2027, 3, 29, 8), True),
])
def test_off_peak_dates_and_boundary(when, covered):
    assert get_fare_for_journey(route("metrolink"), Pass.OLDER_PERSON, when, True).is_free == covered


def test_disabled_plus_is_distinct_from_standard_disabled():
    when = datetime(2026, 10, 19, 8, 30)
    assert not get_fare_for_journey(route("metrolink"), Pass.DISABLED_PERSON, when).is_free
    for kind in (Pass.DISABLED_PLUS, Pass.TRAVEL_PLUS):
        assert get_fare_for_journey(route("metrolink"), kind, when).is_free
    assert get_fare_for_journey(route("bee_bus"), Pass.DISABLED_PERSON, when).is_free


def test_pass_choices_are_filtered_and_aliases_not_duplicated():
    assert Pass.SENIOR_RAILCARD not in relevant_passes(route("bee_bus"))
    assert Pass.SENIOR_RAILCARD not in relevant_passes(route("metrolink"))
    assert Pass.SENIOR_RAILCARD in relevant_passes(route("rail"))
    assert Pass.TRAVEL_VOUCHERS in relevant_passes(route("ring_and_ride"))
    assert Pass.TRAVEL_VOUCHERS not in relevant_passes(route("rail"))
    assert Pass.DISABLED_PLUS in relevant_passes(route("metrolink"))
    assert Pass.TRAVEL_PLUS in relevant_passes(route("ring_and_ride"))


def test_senior_railcard_is_discount_not_free():
    result = get_fare_for_journey(route("rail"), Pass.SENIOR_RAILCARD, datetime(2026, 10, 19, 10))
    assert result.discounted and not result.is_free and result.fare_pence is None
    assert not get_fare_for_journey(route("bee_bus"), Pass.SENIOR_RAILCARD, datetime(2026, 10, 19, 10)).applicable


def test_unknown_scope_and_unknown_prices_never_mean_free():
    for scope in (False, None):
        result = get_fare_for_journey(route("bee_bus", within=scope), Pass.OLDER_PERSON, datetime(2026, 10, 19, 10))
        assert not result.is_free and result.fare_unverified
    assert get_fare_for_journey(route("ring_and_ride"), Pass.NONE, datetime(2026, 10, 19, 10)).fare_pence is None


def test_mixed_journey_cannot_be_treated_as_free_bus_only():
    result = get_fare_for_journey(route("bee_bus", ["bus", "tram"]), Pass.OLDER_PERSON, datetime(2026, 10, 19, 8, 30))
    assert not result.is_free and result.addon_required


def test_utc_departure_is_evaluated_in_london_time():
    # 08:30 UTC is 09:30 BST on this date.
    result = get_fare_for_journey(route("metrolink"), Pass.OLDER_PERSON,
                                  datetime(2026, 10, 19, 8, 30, tzinfo=timezone.utc), True)
    assert result.is_free


def test_unknown_holiday_year_and_historic_rules_are_not_guessed():
    result = get_fare_for_journey(route("metrolink"), Pass.OLDER_PERSON, datetime(2028, 1, 3, 8), True)
    assert not result.is_free and result.fare_unverified
    result = get_fare_for_journey(route("bee_bus"), Pass.OLDER_PERSON, datetime(2026, 2, 2, 8))
    assert not result.is_free and result.fare_unverified


def test_ring_and_ride_does_not_claim_bank_holiday_service():
    result = get_fare_for_journey(route("ring_and_ride"), Pass.TRAVEL_PLUS, datetime(2026, 5, 25, 10))
    assert not result.applicable and result.fare_pence is None


@pytest.mark.parametrize("minute,price", [(29, None), (30, 160)])
def test_ring_and_ride_exact_morning_boundary(minute, price):
    result = get_fare_for_journey(route("ring_and_ride"), Pass.OLDER_PERSON, datetime(2026, 10, 19, 9, minute))
    assert result.fare_pence == price
    assert result.fare_unverified == (price is None)
