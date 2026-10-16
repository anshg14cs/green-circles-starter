"""Stockport Go: browser-native voice/location with clearly marked demo journeys."""

from html import escape
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

from src.browser_controls import browser_control
from src.contracts import BookingRequest, JourneyStep, RouteOption, TravelPreferences, TravelRequest
from src.route_overview import journey_summary, route_timeline
from src.fares import PASS_LABELS, get_fare_for_journey, journey_modes, relevant_passes

st.set_page_config(page_title="Stockport Go", page_icon="🚌", layout="centered")
st.markdown("""
<style>
.stApp { background: #fff; color: #102e52; }
.block-container { max-width: 760px; padding-top: 1.5rem; }
.stApp p, .stApp label, .stApp li { font-size: 1.35rem; line-height: 1.5; }
.stApp h1 { font-size: 2.7rem; color: #124f91; }
.stApp h2 { font-size: 2rem; }
.stApp h3 { font-size: 1.8rem; }
.stTextInput input { font-size: 1.4rem; min-height: 3.8rem; background: white; color: #102e52; }
.stButton button { min-height: 4rem; margin: .3rem 0; border-radius: 12px; }
.stButton button p { font-size: 1.4rem; font-weight: 600; }
.stButton button[kind="primary"] { background: #1456a0; color: white; border-color: #1456a0; }
.stButton button[kind="secondary"] { background: white; color: #123c68; border: 2px solid #174b80; }
.stButton button:focus-visible { outline: 4px solid #ac5800; outline-offset: 3px; }
.timeline { list-style: none; padding-left: 1rem; }
.timeline li { border-left: 5px solid #1456a0; padding: 0 0 1rem 1.7rem; position: relative; }
.timeline li::before { content: ''; position: absolute; left: -12px; top: 6px;
    height: 19px; width: 19px; border: 4px solid #1456a0; border-radius: 50%; background: white; }
.timeline li:last-child { border-color: transparent; padding-bottom: 0; }
.overview-summary { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem; margin: 0; color: #102e52; }
.overview-summary div { display: flex; flex-direction: column; padding: 1.1rem;
    background: #edf5ff; border-radius: 12px; border: 1px solid #b8cee7; }
.overview-summary dt { font-size: 1.25rem; line-height: 1.4; }
.overview-summary dd { order: -1; margin: 0 0 .5rem; font-size: 1.9rem; font-weight: 750; line-height: 1.2; }
.overview-timeline { margin: 1rem 0; }
.overview-timeline li { padding-bottom: 1.7rem; padding-left: 1.5rem; }
.stop-name { display: block; font-size: 1.6rem; line-height: 1.35; overflow-wrap: anywhere; }
.stop-detail { display: block; font-size: 1.25rem; line-height: 1.5; margin-top: .3rem; }
.stop-facilities { display: flex; flex-wrap: wrap; gap: .75rem; margin-top: .6rem; }
.facility-badge { display: inline-flex; align-items: center; justify-content: center;
    width: 56px; height: 56px; background: #1456a0; color: white;
    border-radius: 8px; flex-shrink: 0; }
.facility-badge svg { width: 36px; height: 36px; }
.facility-badge:focus-visible { outline: 3px solid #ac5800; outline-offset: 3px; }
.stApp .overview-demo-note { color: #526174; font-size: 1.05rem; line-height: 1.5; margin: 1rem 0; }
@media (max-width: 560px) {
    .overview-summary { grid-template-columns: 1fr; gap: .75rem; }
}
.instruction { background: #edf5ff; border-left: 7px solid #1456a0; padding: 1.3rem;
    font-size: 2rem; font-weight: bold; line-height: 1.4; border-radius: 8px; }
.journey-instruction { padding: 1.7rem; color: #102e52; }
.journey-instruction strong { display: block; font-size: clamp(2.4rem, 5vw, 3.25rem);
    font-weight: 800; line-height: 1.2; }
.journey-instruction .step-detail { display: block; margin-top: 1rem;
    font-size: 1.35rem; line-height: 1.5; font-weight: normal; }
.journey-summary { padding: 1rem; border-radius: 12px; background: #f4f7fb;
    font-size: 1.35rem; line-height: 1.5; }
.journey-summary strong { display: block; margin-bottom: .75rem; }
.journey-summary span { display: block; }
.booking-journey { padding: 1.25rem; border: 1px solid #b8cee7; border-radius: 16px; }
.booking-route { font-size: 2.1rem; font-weight: 750; line-height: 1.35; margin-bottom: 1.25rem;
    overflow-wrap: anywhere; }
.booking-facts dd { font-size: 1.6rem; }
@media (max-width: 560px) {
    .booking-facts { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .booking-facts > div:last-child { grid-column: 1 / -1; }
}
.fare-result { background: #edf5ff; border-left: 6px solid #1456a0; padding: 1.5rem; border-radius: 12px; }
.fare-result strong { display: block; font-size: 2rem; line-height: 1.3; }
.fare-result span { display: block; font-size: 1.3rem; line-height: 1.5; margin-top: .75rem; }

</style>
""", unsafe_allow_html=True)

PREFERENCES = {
    "minimise_walking": "Less walking", "minimise_changes": "Fewer changes",
    "step_free": "Step-free journey", "wheelchair_accessible": "Wheelchair accessible",
}
for key, value in {"screen": "plan", "origin": "", "destination": "", "pending_destination": "",
                   "location_status": "locating", "latitude": None, "longitude": None,
                   "step_index": 0, "selected_travel_pass": None, "has_tram_train_addon": False,
                   **dict.fromkeys(PREFERENCES, False)}.items():
    st.session_state.setdefault(key, value)

# Discard personal details from sessions opened before the prototype schema changed.
for legacy_key in ("passenger_name", "phone_number", "_passenger_name", "_phone_number"):
    st.session_state.pop(legacy_key, None)
if hasattr(st.session_state.get("booking_request"), "phone_number"):
    st.session_state.pop("booking_request", None)


def remember(key):
    st.session_state[key] = st.session_state[f"_{key}"]


def go_to(screen):
    st.session_state.screen = screen
    st.rerun()


def choose_destination(text):
    st.session_state.pending_destination = text.strip()
    go_to("confirm")


def demo_route(bookable=False):
    return RouteOption(
        id="demo-minibus" if bookable else "demo-bus",
        name="Example accessible minibus" if bookable else "Example bus journey", duration_minutes=30,
        walking_minutes=5, changes=0, accessible=True, bookable=bookable,
        booking_type="prototype_request" if bookable else None,
        fare_service="ring_and_ride" if bookable else "bee_bus", within_greater_manchester=True,
        steps=[
            JourneyStep("Walk or wheel to the example bus stop.", "walk", "Example bus stop"),
            JourneyStep("Take the example bus. This is a demonstration service.", "bus", "Example bus stop"),
            JourneyStep("Stay on the bus until the example destination stop.", "bus", "Example midway stop"),
            JourneyStep("Your example stop is next. Get ready to leave the bus.", "bus", "Example destination stop"),
            JourneyStep("This is your example stop. Get off here. The demonstration journey is complete.",
                        "bus", "Example destination stop"),
        ],
    )


def demo_notice():
    st.warning("Demonstration only — not a real route. Do not use these directions to travel.")


def booking_details(request, route):
    st.subheader("Your journey")
    transport = "Accessible minibus" if route.fare_service == "ring_and_ride" else route.name
    day = st.session_state.booking_date
    st.markdown(
        '<div class="booking-journey"><div class="booking-route">' + escape(request.origin) + ' → ' +
        escape(request.destination) + '</div><dl class="overview-summary booking-facts">' +
        '<div><dt>Leaving at</dt><dd>' + st.session_state.booking_time.strftime("%H:%M") + '</dd></div>' +
        '<div><dt>Travel date</dt><dd>' + f'{day.day} {day:%B}' + '</dd></div>' +
        '<div><dt>Transport</dt><dd>' + escape(transport) + '</dd></div></dl></div>',
        unsafe_allow_html=True,
    )


st.title("Stockport Go")

if st.session_state.screen in ("plan", "confirm"):
    if st.session_state.location_status == "found":
        st.success("✓ Current location found")
        st.write("Your journey starts from Your current location.")
    else:
        location = browser_control(data={"kind": "location"}, key="location_control",
                                   on_event_change=lambda: None)
        event = location.event
        if event:
            if event["type"] == "location":
                st.session_state.latitude = event["latitude"]
                st.session_state.longitude = event["longitude"]
                st.session_state.location_accuracy = event["accuracy"]
                st.session_state.location_status = "found"
                st.session_state.origin = "Your current location"
            else:
                st.session_state.location_status = "error"
                st.session_state.location_error = event["message"]
            st.rerun()
        if st.session_state.location_status == "error":
            st.info(st.session_state.location_error)
            st.session_state._origin = st.session_state.origin
            st.text_input("Starting place (if location is unavailable)", key="_origin",
                          on_change=remember, args=("origin",))
        else:
            st.write("Your journey will start from Your current location once it is found.")

    if st.session_state.screen == "plan":
        st.header("Where would you like to go?")
        voice = browser_control(data={"kind": "destination"}, key="destination_voice",
                                on_event_change=lambda: None)
        if voice.event and voice.event.get("text", "").strip():
            choose_destination(voice.event["text"])
        st.subheader("Popular places")
        places = ("Home", "Stepping Hill Hospital", "Merseyway Shopping Centre", "Stockport Interchange")
        columns = st.columns(2)
        for index, place in enumerate(places):
            with columns[index % 2]:
                if st.button(place, use_container_width=True):
                    choose_destination(place)
        st.caption("Home is a demo shortcut. No home address is saved.")
        with st.expander("Prefer to type your destination?"):
            typed = st.text_input("Destination", key="typed_destination")
            if st.button("Use this destination", use_container_width=True):
                if typed.strip():
                    choose_destination(typed)
                else:
                    st.error("Please enter a destination.")
        with st.expander("Your travel needs (optional)"):
            st.write("Choose anything that would help you.")
            for key, label in PREFERENCES.items():
                st.session_state[f"_{key}"] = st.session_state[key]
                st.checkbox(label, key=f"_{key}", on_change=remember, args=(key,))
        st.caption("Speech input may use your browser's online speech service.")
    else:
        st.header("You said:")
        st.markdown('<div class="instruction">' + escape(st.session_state.pending_destination) + '</div>',
                    unsafe_allow_html=True)
        if st.session_state.pending_destination == "Home":
            st.info("Home is a demonstration destination. We do not have your home address.")
        ready = bool(st.session_state.origin.strip())
        if not ready:
            st.info("Please allow location, or enter a starting place above if location could not be found.")
        if st.button("Yes, continue", type="primary", disabled=not ready, use_container_width=True):
            st.session_state.destination = st.session_state.pending_destination
            st.session_state.travel_request = TravelRequest(
                st.session_state.origin.strip(), st.session_state.destination,
                TravelPreferences(**{key: st.session_state[key] for key in PREFERENCES}),
            )
            st.session_state.route = demo_route()
            st.session_state.pop("booking_request", None)
            go_to("overview")
        if st.button("Try again", use_container_width=True):
            go_to("plan")
        if st.button("Back", use_container_width=True):
            go_to("plan")

elif st.session_state.screen == "overview":
    st.header("Directions")
    request, route = st.session_state.travel_request, st.session_state.route
    st.write("From")
    st.subheader("📍 " + request.origin)
    st.write("To")
    st.subheader("📍 " + request.destination)
    if route.bookable:
        st.write(route.name)
    st.subheader("Journey summary")
    st.markdown(journey_summary(route), unsafe_allow_html=True)
    if route.bookable:
        if st.button("Book this journey", type="primary", use_container_width=True):
            st.session_state.setdefault("booking_date", datetime.now(ZoneInfo("Europe/London")).date() + timedelta(days=1))
            st.session_state.setdefault("booking_time", time(10, 0))
            go_to("booking")
    else:
        if st.button("Start this journey", type="primary", use_container_width=True):
            st.session_state.step_index = 0
            go_to("guidance")
    st.markdown(route_timeline(request.origin, request.destination, route), unsafe_allow_html=True)
    selected = [label for key, label in PREFERENCES.items() if getattr(request.preferences, key)]
    if selected:
        st.write("Your needs: " + ", ".join(selected))
    st.markdown('<p class="overview-demo-note">Demo route and facilities only — unverified and not matched to your location or needs.</p>',
                unsafe_allow_html=True)
    alternative = "Show ordinary bus demo" if route.bookable else "Try bookable minibus demo"
    if st.button(alternative, use_container_width=True):
        st.session_state.route = demo_route(bookable=not route.bookable)
        st.session_state.pop("booking_request", None)
        go_to("overview")
    if st.button("Back", use_container_width=True):
        go_to("plan")

elif st.session_state.screen == "booking":
    request, route = st.session_state.travel_request, st.session_state.route
    if not route.bookable:
        go_to("overview")
    st.header("Review your booking request")
    booking_details(request, route)
    st.subheader("Your travel pass")
    choices = relevant_passes(route)
    if st.session_state.selected_travel_pass not in choices:
        st.session_state.selected_travel_pass = None
    for offset in range(0, len(choices), 2):
        columns = st.columns(2)
        for column, option in zip(columns, choices[offset:offset + 2]):
            selected = st.session_state.selected_travel_pass == option
            with column:
                if st.button(("✓ " if selected else "") + PASS_LABELS[option], key=f"pass_{option.value}",
                             type="primary" if selected else "secondary", use_container_width=True):
                    st.session_state.selected_travel_pass = option
                    st.rerun()
    travel_pass = st.session_state.selected_travel_pass
    show_addon = travel_pass is not None and travel_pass.value == "older_person" and bool(journey_modes(route) & {"tram", "rail"})
    if show_addon:
        if st.button(("✓ " if st.session_state.has_tram_train_addon else "") + "I have a valid £10 yearly tram and train add-on",
                     type="primary" if st.session_state.has_tram_train_addon else "secondary", use_container_width=True):
            st.session_state.has_tram_train_addon = not st.session_state.has_tram_train_addon
            st.rerun()
    fare = None
    if travel_pass is not None:
        fare = get_fare_for_journey(
            route, travel_pass, datetime.combine(st.session_state.booking_date, st.session_state.booking_time),
            has_tram_train_addon=show_addon and st.session_state.has_tram_train_addon,
        )
        st.markdown('<div class="fare-result" role="status"><strong>' + escape(fare.message) +
                    '</strong><span>' + escape(fare.detail) + '</span></div>', unsafe_allow_html=True)
    if st.button("Confirm booking", type="primary", disabled=fare is None, use_container_width=True):
        st.session_state.booking_request = BookingRequest(
            route_id=route.id, origin=request.origin, destination=request.destination,
            travel_date=st.session_state.booking_date, travel_time=st.session_state.booking_time,
            accessibility_needs=request.preferences, travel_pass=travel_pass,
            has_tram_train_addon=show_addon and st.session_state.has_tram_train_addon,
            fare_pence=fare.fare_pence, fare_unverified=fare.fare_unverified,
        )
        go_to("booking_ready")
    st.markdown('<p class="overview-demo-note">Sample journey and fare using Ring &amp; Ride rules. No request will be sent.</p>'
                if route.fare_service == "ring_and_ride" else
                '<p class="overview-demo-note">Prototype journey. No request will be sent.</p>', unsafe_allow_html=True)
    if st.button("Back", use_container_width=True):
        go_to("overview")

elif st.session_state.screen == "booking_ready":
    booking = st.session_state.get("booking_request")
    if not booking or not st.session_state.route.bookable or booking.route_id != st.session_state.route.id:
        go_to("overview")
    st.header("Booking request ready")
    st.write("In a real service, this request would now be sent to the transport provider.")
    st.info("Prototype only. Nothing has been sent or reserved.")
    if st.button("Start journey", type="primary", use_container_width=True):
        st.session_state.step_index = 0
        go_to("guidance")
    if st.button("Back", use_container_width=True):
        go_to("booking")

else:
    st.header("Your journey")
    route, request = st.session_state.route, st.session_state.travel_request
    index = st.session_state.step_index
    step = route.steps[index]
    demo_notice()
    st.write(f"Step {index + 1} of {len(route.steps)}")
    # Present the same instruction as a main action with any supporting sentences below.
    action, separator, detail = step.instruction.partition(". ")
    st.markdown(
        '<div class="instruction journey-instruction"><strong>' + escape(action + ("." if separator else "")) +
        '</strong>' + ('<span class="step-detail">' + escape(detail) + '</span>' if detail else '') + '</div>',
        unsafe_allow_html=True,
    )
    previous, following = st.columns(2)
    with previous:
        if st.button("Previous step", disabled=index == 0, use_container_width=True):
            st.session_state.step_index -= 1
            st.rerun()
    with following:
        if st.button("Next step", disabled=index == len(route.steps) - 1, type="primary", use_container_width=True):
            st.session_state.step_index += 1
            st.rerun()
    voice, summary = st.columns([1, 1.5], vertical_alignment="center")
    with voice:
        browser_control(data={"kind": "directions", "current": "Demonstration only. " + step.instruction},
                        key="journey_voice")
    with summary:
        mode = "Walk or wheel" if step.mode == "walk" else "Bus"
        st.markdown(
            '<div class="journey-summary"><strong>To: ' + escape(request.destination) + '</strong>' +
            '<span>' + mode + '</span>' +
            f'<span>{route.duration_minutes} minutes total</span>' +
            f'<span>{route.walking_minutes} minutes walking / wheeling</span></div>',
            unsafe_allow_html=True,
        )
    if index == len(route.steps) - 1:
        st.success("You have finished the demonstration.")
    with st.expander("View all stops", expanded=False):
        st.write("Example bus stop → Example midway stop → Example destination stop")
    if st.button("Back to directions", use_container_width=True):
        go_to("overview")
