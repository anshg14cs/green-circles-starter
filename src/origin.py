"""Station-first origin UI; browser coordinates stay out of the visible interface."""

import streamlit as st

from src import browser_controls
from src.stations import STATIONS, STATIONS_BY_ID, nearest_station


def select_station(station, source):
    st.session_state.origin = station.name
    st.session_state.origin_station_id = station.id
    st.session_state.origin_source = source
    st.session_state.location_status = "found"
    st.rerun()


def render_origin():
    st.session_state.setdefault("origin_station_id", None)
    st.session_state.setdefault("origin_source", None)
    st.session_state.setdefault("nearest_station_id", None)
    st.session_state.pop("_origin", None)  # Retire the old free-text origin widget.
    station = STATIONS_BY_ID.get(st.session_state.origin_station_id)
    if station:
        st.session_state.origin = station.name
        st.subheader("Your starting point")
        st.subheader("📍 " + station.name)
        if st.session_state.origin_source == "automatic":
            st.success("Location found")
        else:
            st.write("Starting point selected")
        return
    # Old sessions must not pass a street/address or generic current-location label onward.
    st.session_state.origin = ""
    if st.session_state.location_status == "found":
        st.session_state.location_status = "locating"
    if st.session_state.location_status in ("locating", "error"):
        location = browser_controls.browser_control(data={"kind": "location", "retry": st.session_state.location_status == "error"}, key="location_control",
                                                   on_event_change=lambda: None)
        event = location.event
        if event:
            # Keep diagnostics separate from precise coordinates and out of the normal UI.
            st.session_state.location_diagnostics = {
                key: event.get(key) for key in ("type", "reason", "secureContext", "permission", "code")
            }
            if event["type"] == "location":
                st.session_state.latitude = event.get("latitude")
                st.session_state.longitude = event.get("longitude")
                st.session_state.location_accuracy = event.get("accuracy")
                match = nearest_station(event.get("latitude"), event.get("longitude"), event.get("accuracy"))
                if match:
                    st.session_state.nearest_station_id = match.station.id
                    if match.automatic:
                        select_station(match.station, "automatic")
                    st.session_state.location_status = "nearby"
                else:
                    st.session_state.location_status = "error"
                    st.session_state.location_error = "We could not find a supported station. Choose your station below."
            else:
                st.session_state.location_status = "error"
                st.session_state.location_error = event["message"]
            st.rerun()
    if st.session_state.location_status == "locating":
        return
    if st.session_state.location_status == "nearby":
        nearest = STATIONS_BY_ID[st.session_state.nearest_station_id]
        st.subheader("Nearest station")
        st.subheader(nearest.name)
        st.write("Start from here?")
        if st.button("Yes", key="confirm_origin_station", type="primary", use_container_width=True):
            select_station(nearest, "confirmed")
        if st.button("Choose another station", key="choose_origin_station", use_container_width=True):
            st.session_state.location_status = "manual"
            st.rerun()
        return
    if st.session_state.location_status == "error":
        st.info(st.session_state.location_error)
    st.subheader("Choose your station")
    for station in STATIONS:
        if st.button(station.name, key=f"origin_{station.id}", use_container_width=True):
            select_station(station, "manual")
