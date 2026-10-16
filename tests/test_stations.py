from math import degrees

import pytest

from src.stations import EARTH_RADIUS_METRES, STATIONS_BY_ID, distance_metres, nearest_station


@pytest.mark.parametrize("station_id", ["stockport-interchange", "stockport-rail", "manchester-piccadilly"])
def test_close_coordinates_select_correct_station(station_id):
    station = STATIONS_BY_ID[station_id]
    match = nearest_station(station.latitude + 0.0001, station.longitude, accuracy_metres=20)
    assert match.station == station and match.automatic
    assert 10 < match.distance_metres < 12


def test_distance_is_great_circle_metres():
    station = STATIONS_BY_ID["stockport-interchange"]
    assert distance_metres(station.latitude, station.longitude, station) == 0
    assert distance_metres(station.latitude + degrees(1000 / EARTH_RADIUS_METRES), station.longitude, station) == pytest.approx(1000)


def test_nearest_outside_threshold_is_not_automatically_the_origin():
    station = STATIONS_BY_ID["stockport-interchange"]
    match = nearest_station(station.latitude + degrees(200 / EARTH_RADIUS_METRES), station.longitude, 10)
    assert match.station == station and not match.automatic
    assert match.distance_metres == pytest.approx(200)


def test_threshold_is_configurable_and_accounts_for_accuracy():
    station = STATIONS_BY_ID["stockport-interchange"]
    latitude = station.latitude + degrees(130 / EARTH_RADIUS_METRES)
    assert nearest_station(latitude, station.longitude, 10).automatic
    assert not nearest_station(latitude, station.longitude, 30).automatic
    assert not nearest_station(latitude, station.longitude, 10, threshold_metres=100).automatic
    assert nearest_station(latitude, station.longitude, 30, threshold_metres=200).automatic


@pytest.mark.parametrize("accuracy", [None, float("nan"), float("inf"), -1, 1000, "unknown"])
def test_unknown_or_poor_accuracy_needs_confirmation(accuracy):
    station = STATIONS_BY_ID["stockport-interchange"]
    assert not nearest_station(station.latitude, station.longitude, accuracy).automatic


@pytest.mark.parametrize("latitude,longitude", [(None, 0), (91, 0), (0, 181), (float("nan"), 0), (0, float("inf")), ("invalid", 0)])
def test_invalid_coordinates_do_not_create_an_origin(latitude, longitude):
    assert nearest_station(latitude, longitude, 20) is None


def test_no_supported_stations_returns_no_match():
    assert nearest_station(53.4, -2.1, 20, stations=()) is None
