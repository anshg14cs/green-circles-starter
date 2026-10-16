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
        send(app, "location_control", {"type": "location", "latitude": 53.4,
                                       "longitude": -2.1, "accuracy": 20})
        assert app.session_state.latitude == 53.4  # Test event, never production data.
        assert app.session_state.longitude == -2.1
        app.checkbox(key="_step_free").check().run()
        send(app, "destination_voice", {"type": "destination", "text": "Stepping Hill Hospital"})
        assert app.session_state.screen == "confirm"
        click(app, "Yes, continue")
        assert app.session_state.travel_request.origin == "Your current location"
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
        assert app.session_state.latitude == 53.4


def test_denied_location_typed_fallback_and_recovery():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location_error", "message": "Permission denied"})
        assert app.session_state.latitude is None
        app.text_input(key="_origin").set_value("Example starting place").run()
        app.text_input(key="typed_destination").set_value("Example destination").run()
        click(app, "Use this destination")
        click(app, "Try again")
        click(app, "Home")
        assert any("do not have your home address" in info.value for info in app.info)
        click(app, "Yes, continue")
        assert app.session_state.travel_request.origin == "Example starting place"
        click(app, "Back")
        send(app, "location_control", {"type": "location", "latitude": 53.5,
                                       "longitude": -2.2, "accuracy": 10})
        assert app.session_state.origin == "Your current location"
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
        send(app, "location_control", {"type": "location", "latitude": 53.4,
                                       "longitude": -2.1, "accuracy": 20})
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
        for value in ("Your current location", "Stepping Hill Hospital", "Accessible minibus", "10:00"):
            assert value in text
        click(app, "Older person's travel pass")
        assert any("Your fare: £1.60" in item.value for item in app.markdown)
        click(app, "Confirm booking")
        booking = app.session_state.booking_request
        assert booking.route_id == "demo-minibus"
        assert booking.origin == "Your current location"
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
        app.text_input(key="_origin").set_value("Demo starting place").run()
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
