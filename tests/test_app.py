"""Flow regression checks; browser hardware events are supplied explicitly."""

from types import SimpleNamespace
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest


def control(**kwargs):
    events = st.session_state.get("test_browser_events", {})
    return SimpleNamespace(event=events.pop(kwargs["key"], None))


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def send(app, key, event):
    app.session_state.test_browser_events = {key: event}
    app.run()
    assert not app.exception


def test_location_voice_confirmation_and_guidance():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        assert not app.exception
        assert not any(widget.label.startswith("Starting place") for widget in app.text_input)
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        assert app.session_state.latitude == 53.408833  # Test event, never production data.
        assert app.session_state.longitude == -2.164095
        app.checkbox(key="_step_free").check().run()
        send(app, "destination_voice", {"type": "destination", "text": "Stepping Hill Hospital"})
        assert app.session_state.screen == "confirm"
        click(app, "Yes, continue")
        assert app.session_state.travel_request.origin == "Stockport Interchange"
        assert app.session_state.travel_request.preferences.step_free
        assert not app.warning
        assert any("Demo route and facilities only" in item.value for item in app.markdown)
        assert not any(b.label in ("Book this journey", "Confirm booking") for b in app.button)
        click(app, "Start this journey")
        assert next(b for b in app.button if b.label == "Previous step").disabled
        for index in range(1, 5):
            click(app, "Next step")
            assert app.session_state.step_index == index
        assert app.success
        assert next(b for b in app.button if b.label == "Next step").disabled
        click(app, "Previous step")
        assert app.session_state.step_index == 3
        click(app, "Back to directions")
        click(app, "Back")
        assert app.checkbox(key="_step_free").value
        assert app.session_state.latitude == 53.408833


def test_denied_location_station_fallback():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location_error", "message": "Permission denied"})
        assert app.session_state.latitude is None
        app.button(key="origin_stockport-rail").click().run()
        app.text_input(key="typed_destination").set_value("Example destination").run()
        click(app, "Use this destination")
        click(app, "Try again")
        click(app, "Home")
        assert any("do not have your home address" in info.value for info in app.info)
        click(app, "Yes, continue")
        assert app.session_state.travel_request.origin == "Stockport railway station"
        click(app, "Back")
        assert app.session_state.origin == "Stockport railway station"
        assert not any(widget.label.startswith("Starting place") for widget in app.text_input)



def test_destination_requires_origin_and_empty_input_is_rejected():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        click(app, "Use this destination")
        assert app.error
        click(app, "Stockport Interchange")
        assert next(b for b in app.button if b.label == "Yes, continue").disabled


def test_bookable_request_carries_pass_and_needs_without_personal_details():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        for key in ("_step_free", "_minimise_walking", "_wheelchair_accessible"):
            app.checkbox(key=key).check().run()
        click(app, "Stepping Hill Hospital")
        click(app, "Yes, continue")
        click(app, "Try bookable minibus demo")
        click(app, "Book this journey")
        assert not app.text_input and not app.checkbox
        assert not app.info
        assert next(b for b in app.button if b.label == "Confirm booking").disabled
        assert not any("Senior Railcard" in b.label for b in app.button)
        assert not any("tram and train add-on" in b.label for b in app.button)
        text = " ".join(item.value for item in app.markdown)
        for value in ("Stockport Interchange", "Stepping Hill Hospital", "Accessible minibus", "10:00"):
            assert value in text
        click(app, "Older person's travel pass")
        assert any("Your fare: £1.60" in item.value for item in app.markdown)
        click(app, "Confirm booking")
        booking = app.session_state.booking_request
        assert booking.route_id == "demo-minibus"
        assert booking.origin == "Stockport Interchange"
        assert booking.destination == "Stepping Hill Hospital"
        assert not hasattr(booking, "passenger_name") and not hasattr(booking, "phone_number")
        assert booking.travel_pass.value == "older_person"
        assert booking.fare_pence == 160 and not booking.fare_unverified
        assert booking.travel_date == app.session_state.booking_date
        assert booking.travel_time == app.session_state.booking_time
        assert booking.accessibility_needs == app.session_state.travel_request.preferences
        assert booking.booking_status == "ready_not_sent"
        assert app.header[0].value == "Booking request ready"
        click(app, "Back")
        assert any(b.label == "✓ Older person's travel pass" for b in app.button)
        click(app, "Travel Plus / Disabled Plus pass")
        assert any("Your fare: £1.10" in item.value for item in app.markdown)
        click(app, "Confirm booking")
        assert app.session_state.booking_request.fare_pence == 110
        click(app, "Start journey")
        assert app.session_state.screen == "guidance" and app.session_state.step_index == 0
        click(app, "Next step")
        click(app, "Back to directions")
        click(app, "Show ordinary bus demo")
        assert not app.session_state.route.bookable
        assert "booking_request" not in app.session_state
        assert not any(b.label in ("Book this journey", "Confirm booking", "Start journey") for b in app.button)
        click(app, "Start this journey")
        assert app.session_state.screen == "guidance"


def test_booking_back_and_unverified_no_pass_request():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location_error", "message": "Permission denied"})
        app.button(key="origin_stockport-rail").click().run()
        click(app, "Stockport Interchange")
        click(app, "Yes, continue")
        click(app, "Try bookable minibus demo")
        click(app, "Book this journey")
        assert not app.text_input
        click(app, "No travel pass")
        assert any("Check the fare before you travel" in item.value for item in app.markdown)
        click(app, "Back")
        assert "booking_request" not in app.session_state
        click(app, "Book this journey")
        assert any(b.label == "✓ No travel pass" for b in app.button)
        click(app, "Confirm booking")
        assert app.session_state.booking_request.fare_pence is None
        assert app.session_state.booking_request.fare_unverified



def test_distant_station_needs_confirmation_and_passes_canonical_origin():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.42,
                                       "longitude": -2.164095, "accuracy": 20})
        assert app.session_state.origin == ""
        assert app.session_state.location_status == "nearby"
        click(app, "Stepping Hill Hospital")
        assert next(b for b in app.button if b.label == "Yes, continue").disabled
        click(app, "Yes")
        assert app.session_state.origin == "Stockport Interchange"
        assert app.session_state.origin_source == "confirmed"
        click(app, "Yes, continue")
        assert app.session_state.travel_request.origin == "Stockport Interchange"


def test_distant_station_can_be_replaced_and_poor_accuracy_does_not_auto_select():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 1000})
        assert app.session_state.origin == ""
        click(app, "Choose another station")
        app.button(key="origin_manchester-piccadilly").click().run()
        assert app.session_state.origin == "Manchester Piccadilly"
        assert app.session_state.origin_source == "manual"


def test_location_retry_after_denial_can_auto_match_another_station():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location_error", "message": "Permission denied"})
        assert app.session_state.origin == ""
        send(app, "location_control", {"type": "location", "latitude": 53.47778,
                                       "longitude": -2.231334, "accuracy": 10})
        assert app.session_state.origin == "Manchester Piccadilly"
        assert app.session_state.origin_source == "automatic"
        assert not any(b.key.startswith("origin_") for b in app.button if b.key)
