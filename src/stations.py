"""Small verified station gazetteer and deterministic, conservative origin matching."""

import json
from dataclasses import dataclass
from math import asin, cos, isfinite, radians, sin, sqrt
from pathlib import Path
from typing import Optional

# Approximate vicinity of a mapped station point, not proof of being on a platform.
# Require the reported accuracy circle to fit inside this radius before auto-selecting.
AUTO_ORIGIN_RADIUS_METRES = 150.0
EARTH_RADIUS_METRES = 6_371_000.0


@dataclass(frozen=True)
class Station:
    id: str
    name: str
    latitude: float
    longitude: float
    type: str
    source_id: str


@dataclass(frozen=True)
class StationMatch:
    station: Station
    distance_metres: float
    automatic: bool


_data = json.loads((Path(__file__).resolve().parent.parent / "data" / "stations.json").read_text())
STATIONS = tuple(Station(**item) for item in _data["stations"])
STATIONS_BY_ID = {station.id: station for station in STATIONS}


def distance_metres(latitude: float, longitude: float, station: Station) -> float:
    """Haversine great-circle distance in metres (not a walking route)."""
    lat1, lat2 = radians(latitude), radians(station.latitude)
    delta_lat = lat2 - lat1
    delta_lon = radians(station.longitude - longitude)
    haversine = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 2 * EARTH_RADIUS_METRES * asin(sqrt(min(1.0, max(0.0, haversine))))


def nearest_station(latitude, longitude, accuracy_metres=None,
                    threshold_metres=AUTO_ORIGIN_RADIUS_METRES, stations=STATIONS) -> Optional[StationMatch]:
    """Return the nearest supported point; invalid coordinates never yield an origin.

    Unknown/poor accuracy or a point outside the threshold always needs confirmation.
    The finite local list is not a claim to cover every station or bus stop.
    """
    try:
        latitude, longitude = float(latitude), float(longitude)
        if not isfinite(latitude) or not isfinite(longitude) or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            return None
    except (ValueError, TypeError):
        return None
    if not stations:
        return None
    station = min(stations, key=lambda item: distance_metres(latitude, longitude, item))
    distance = distance_metres(latitude, longitude, station)
    try:
        accuracy = float(accuracy_metres)
        reliable = isfinite(accuracy) and accuracy >= 0
    except (ValueError, TypeError):
        accuracy, reliable = 0, False
    return StationMatch(station, distance, reliable and distance + accuracy <= threshold_metres)
