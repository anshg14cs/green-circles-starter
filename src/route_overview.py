"""Presentation helpers and explicitly fictional facilities for the demo overview."""

from html import escape

from src.contracts import RouteOption

# These facilities describe fictional example stops, never real transport locations.
DEMO_STOP_METADATA = {
    "Example bus stop": {"detail": "Board the bus", "facilities": ("step_free", "seats", "shelter")},
    "Example step-free change stop": {"detail": "Change to the second bus", "facilities": ("step_free", "wheelchair", "help")},
    "Example midway stop": {"detail": "Stay on the bus", "facilities": ("wheelchair", "help")},
    "Example destination stop": {"detail": "Leave the bus", "facilities": ("step_free", "toilets", "help")},
}

# Original SVG equivalent of the recognised wheelchair-access symbol; no branded
# TfGM/TfL artwork is redistributed. Blue/white transport signage reference:
# https://www.gov.uk/government/publications/buses-and-coaches-features-and-help-for-disabled-people/buses-and-coaches-features-and-help-for-disabled-people
ACCESS_SYMBOL = '<circle cx="11" cy="4" r="2"/><path d="M10 7v7h7l3 6h2M10 10h6M7 11a6 6 0 1 0 8 8"/>'

# A continuous ramp between level landings, with an arrow showing step-free passage.
STEP_FREE_SYMBOL = '<path d="M2 20h5l10-8h5M5 12l12-9M11 3h6v6"/>'

FACILITIES = {
    "step_free": ("Step-free access", STEP_FREE_SYMBOL),
    "seats": ("Seating available", '<path d="M7 3v11h12v7M7 14v7M3 10h12"/>'),
    "shelter": ("Shelter available", '<path d="m2 8 10-6 10 6M4 8v14M20 8v14M7 16h10M8 16v5M16 16v5"/>'),
    "wheelchair": ("Wheelchair accessible", ACCESS_SYMBOL),
    "toilets": ("Toilets", '<circle cx="5" cy="4" r="2"/><circle cx="18" cy="4" r="2"/><path d="M3 9h4v6H3ZM4 15v6M6 15v6M18 8l-4 8h8l-4-8ZM17 16v5M19 16v5M11 2v20"/>'),
    "help": ("Help point", '<circle cx="12" cy="12" r="10"/><path d="M9 8a3 3 0 0 1 6 0c0 3-3 2-3 5M12 17h.01"/>'),
}


def journey_summary(route: RouteOption) -> str:
    items = (
        (f"{route.duration_minutes} minutes", "Total time"),
        (f"{route.walking_minutes} minutes", "Walking / wheeling"),
        ("No changes" if route.changes == 0 else f"{route.changes} change" + ("s" if route.changes != 1 else ""), "Transfers"),
    )
    return '<dl class="overview-summary">' + ''.join(
        '<div><dt>' + label + '</dt><dd>' + escape(value) + '</dd></div>' for value, label in items
    ) + '</dl>'


def stop_display_name(stop: str, destination: str) -> str:
    """Present fictional stop identifiers without changing the underlying sample data."""
    return {
        "Example bus stop": "Bus stop",
        "Example stepped bus stop": "Bus stop with steps",
        "Example change stop": "Change stop",
        "Example step-free change stop": "Step-free change stop",
        "Example midway stop": "Intermediate stop",
        "Example destination stop": destination,
    }.get(stop, stop)


def route_timeline(origin: str, destination: str, route: RouteOption) -> str:
    stops = [(origin, "Start here", ())]
    stops.append(("Walk or wheel to stop" if route.wheelchair_accessible else "Walk to stop",
                  "Go to the bus stop", ()))
    for stop in dict.fromkeys(step.stop for step in route.steps if step.stop):
        metadata = DEMO_STOP_METADATA.get(stop, {"detail": "", "facilities": ()})
        stops.append((stop_display_name(stop, destination), metadata["detail"], metadata["facilities"]))
    if stops[-1][0] != destination:
        stops.append((destination, "Your destination", ()))
    rows = []
    for name, detail, facilities in stops:
        badges = []
        for facility in facilities:
            label, paths = FACILITIES[facility]
            badges.append(
                '<span class="facility-badge" role="img" tabindex="0" aria-label="' + escape(label, quote=True) +
                '" title="' + escape(label, quote=True) + '"><svg viewBox="0 0 24 24" fill="none" '
                'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
                'stroke-linejoin="round" aria-hidden="true">' + paths + '</svg></span>'
            )
        rows.append('<li><strong class="stop-name">' + escape(name) + '</strong>' +
                    '<span class="stop-detail">' + escape(detail) + '</span>' +
                    ('<div class="stop-facilities">' + ''.join(badges) + '</div>' if badges else '') + '</li>')
    return '<ol class="timeline overview-timeline" aria-label="Journey stops and facilities">' + ''.join(rows) + '</ol>'
