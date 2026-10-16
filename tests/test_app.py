"""Flow regression checks; browser hardware events are supplied explicitly."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest


@pytest.fixture(autouse=True)
def offline_speech(monkeypatch):
    # Integration tests must never spend money or depend on live API credentials.
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def control(**kwargs):
    if kwargs["data"]["kind"] == "directions":
        assert kwargs["data"]["current"] == st.session_state.route.steps[st.session_state.step_index].instruction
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
        assert any("Prototype journey data" in item.value for item in app.markdown)
        assert sum("Prototype journey data" in item.value for item in app.markdown) == 1
        assert not any("demo" in button.label.lower() for button in app.button)
        timeline = next(item.value for item in app.markdown if 'class="timeline overview-timeline"' in item.value)
        assert "Example" not in timeline and "Facilities not checked" not in timeline
        assert timeline.count('<strong class="stop-name">Stepping Hill Hospital</strong>') == 1
        assert not any(b.label in ("Book this journey", "Confirm booking") for b in app.button)
        click(app, "Start this journey")
        assert next(b for b in app.button if b.label == "Previous step").disabled
        for index in range(1, 5):
            click(app, "Next step")
            assert app.session_state.step_index == index
        assert app.success[0].value == "You have arrived."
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
        assert not any(button.label == "Home" for button in app.button)
        click(app, "Merseyway Shopping Centre")
        click(app, "Yes, continue")
        assert app.session_state.travel_request.origin == "Stockport railway station"
        assert app.session_state.travel_request.destination == "Merseyway Shopping Centre"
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
        click(app, "View accessible transport option")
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
        assert any(b.label == "Continue to journey preview" for b in app.button)
        assert not any(b.label == "Start journey" for b in app.button)
        click(app, "Back")
        assert any(b.label == "✓ Older person's travel pass" for b in app.button)
        click(app, "Travel Plus pass")
        assert any("Your fare: £1.10" in item.value for item in app.markdown)
        click(app, "Confirm booking")
        assert app.session_state.booking_request.fare_pence == 110
        click(app, "Continue to journey preview")
        assert app.session_state.screen == "guidance" and app.session_state.step_index == 0
        assert app.header[0].value == "Journey preview"
        assert app.session_state.booking_request.booking_status == "ready_not_sent"
        click(app, "Next step")
        assert app.header[0].value == "Journey preview"
        click(app, "Back to directions")
        click(app, "View standard bus option")
        assert not app.session_state.route.bookable
        assert "booking_request" not in app.session_state
        assert not any(b.label in ("Book this journey", "Confirm booking", "Continue to journey preview") for b in app.button)
        click(app, "Start this journey")
        assert app.session_state.screen == "guidance"
        assert app.header[0].value == "Your journey"


def test_booking_back_and_unverified_no_pass_request():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location_error", "message": "Permission denied"})
        app.button(key="origin_stockport-rail").click().run()
        click(app, "Stockport Interchange")
        click(app, "Yes, continue")
        click(app, "View accessible transport option")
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



@pytest.mark.parametrize("keys,route_id", [
    ((), "demo-fast"),
    (("_minimise_walking",), "demo-low-walking"),
    (("_minimise_changes",), "demo-simple"),
    (("_step_free",), "demo-simple"),
    (("_wheelchair_accessible",), "demo-simple"),
    (("_minimise_walking", "_minimise_changes", "_step_free", "_wheelchair_accessible"), "demo-simple"),
])
def test_preference_selected_route_completes_guidance_and_survives_minibus_switch(keys, route_id):
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        for key in keys:
            app.checkbox(key=key).check().run()
        click(app, "Stepping Hill Hospital")
        click(app, "Yes, continue")
        route = app.session_state.route
        assert route.id == route_id
        text = " ".join(item.value for item in app.markdown)
        assert route.name in text
        assert ("Recommended for" in text) == bool(keys)
        click(app, "Start this journey")
        for index in range(len(route.steps)):
            assert app.session_state.step_index == index
            assert any(f"Step {index + 1} of {len(route.steps)}" in item.value for item in app.markdown)
            if index < len(route.steps) - 1:
                click(app, "Next step")
        assert app.success
        click(app, "Previous step")
        assert app.session_state.step_index == len(route.steps) - 2
        click(app, "Back to directions")
        click(app, "View accessible transport option")
        assert app.session_state.route.id == "demo-minibus"
        click(app, "View standard bus option")
        assert app.session_state.route.id == route_id


def test_no_accessible_candidate_shows_recovery_instead_of_start():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        click(app, "Stepping Hill Hospital")
        with patch("src.route_engine.select_best_route", return_value=None):
            click(app, "Yes, continue")
        assert app.error
        assert not any(b.label in ("Start this journey", "Book this journey") for b in app.button)
        click(app, "Back")
        assert app.session_state.screen == "plan"



@pytest.mark.parametrize("speech,destination,expected_needs,route_id", [
    ("I want to go to Stepping Hill Hospital", "Stepping Hill Hospital", (), "demo-fast"),
    ("Take me to Stepping Hill Hospital but I can't walk very far", "Stepping Hill Hospital", ("minimise_walking",), "demo-low-walking"),
    ("I want to go to Merseyway and I'd rather not change buses", "Merseyway Shopping Centre", ("minimise_changes",), "demo-simple"),
    ("Take me to Stockport station. I use a wheelchair", "Stockport railway station", ("wheelchair_accessible", "step_free"), "demo-simple"),
    ("I struggle with stairs", None, ("step_free",), "demo-simple"),
    ("I want to go to Stepping Hill Hospital, but I can't walk very far and I don't want to change buses.",
     "Stepping Hill Hospital", ("minimise_walking", "minimise_changes"), "demo-simple"),
])
def test_natural_speech_sets_destination_and_preferences_and_selects_route(speech, destination, expected_needs, route_id):
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        send(app, "destination_voice", {"type": "destination", "text": speech})
        if destination is None:
            assert app.session_state.screen == "plan" and app.info
            assert app.checkbox(key="_step_free").value
            click(app, "Stepping Hill Hospital")
            destination = "Stepping Hill Hospital"
        assert app.session_state.screen == "confirm"
        assert app.session_state.pending_destination == destination
        if expected_needs:
            assert any("We also understood:" in item.value for item in app.markdown)
        for key in expected_needs:
            assert app.checkbox(key="_" + key).value
        click(app, "Yes, continue")
        assert app.session_state.travel_request.destination == destination
        for key in expected_needs:
            assert getattr(app.session_state.travel_request.preferences, key)
        assert app.session_state.route.id == route_id


def test_interpreted_needs_can_be_changed_on_confirmation():
    with patch("src.browser_controls.browser_control", side_effect=control):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        send(app, "destination_voice", {"type": "destination", "text": "Take me to Merseyway but I need less walking and no changes"})
        assert app.checkbox(key="_minimise_changes").value
        app.checkbox(key="_minimise_changes").uncheck().run()
        click(app, "Yes, continue")
        assert app.session_state.route.id == "demo-low-walking"
        assert not app.session_state.travel_request.preferences.minimise_changes


def test_typed_destination_is_not_parsed_as_speech():
    with patch("src.browser_controls.browser_control", side_effect=control), patch("src.ai_preferences.parse_travel_request") as parser:
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        typed = "Stepping Hill Hospital but no changes"
        app.text_input(key="typed_destination").set_value(typed).run()
        click(app, "Use this destination")
        assert app.session_state.pending_destination == typed
        click(app, "Yes, continue")
        assert not app.session_state.travel_request.preferences.minimise_changes
        assert app.session_state.route.id == "demo-fast"
        parser.assert_not_called()


def test_api_failure_does_not_break_voice_to_route_flow(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    with patch("src.browser_controls.browser_control", side_effect=control), patch("src.ai_preferences._interpret_with_ai", side_effect=TimeoutError):
        app = AppTest.from_file("../app.py").run()
        send(app, "location_control", {"type": "location", "latitude": 53.408833,
                                       "longitude": -2.164095, "accuracy": 20})
        send(app, "destination_voice", {"type": "destination", "text": "Take me to Merseyway but I cannot walk far"})
        click(app, "Yes, continue")
        assert app.session_state.route.id == "demo-low-walking"


@pytest.mark.parametrize('reason,permission,code,message', [
    ('permission_denied', 'denied', None,
     'Location is turned off for Stockport Go. Allow location in your browser settings, then tap Try location again.'),
    ('permission_denied', 'prompt', 1,
     'Location is not allowed. Please allow location in your browser settings and try again.'),
    ('position_unavailable', 'granted', 2,
     "We can't find your location right now. Please move somewhere with a better signal and try again."),
    ('timeout', 'granted', 3, 'Finding your location is taking too long. Please try again.'),
    ('insecure_context', 'unknown', None,
     'Location cannot be used from this web address. Open Stockport Go using a secure connection and try again.'),
    ('unsupported', 'unknown', None,
     'This browser cannot find your location. Please choose your station below.'),
])
def test_structured_location_errors_keep_station_fallback(reason, permission, code, message):
    with patch('src.browser_controls.browser_control', side_effect=control) as browser:
        app = AppTest.from_file('../app.py').run()
        initial = next(call for call in browser.call_args_list if call.kwargs['key'] == 'location_control')
        assert initial.kwargs['data']['retry'] is False
        event = dict(type='location_error', reason=reason, permission=permission,
                     code=code, secureContext=reason != 'insecure_context', message=message)
        send(app, 'location_control', event)
        assert app.session_state.location_status == 'error'
        assert [item.value for item in app.info] == [message]
        assert app.session_state.location_diagnostics == {key: event[key] for key in
                                                        ('type', 'reason', 'secureContext', 'permission', 'code')}
        assert not any(widget.label.startswith('Starting place') for widget in app.text_input)
        retry = [call for call in browser.call_args_list if call.kwargs['key'] == 'location_control'][-1]
        assert retry.kwargs['data']['retry'] is True
        # A new successful result after a failure still uses conservative station matching.
        send(app, 'location_control', dict(type='location', latitude=53.408833,
                                          longitude=-2.164095, accuracy=20,
                                          secureContext=True, permission='granted'))
        assert app.session_state.origin == 'Stockport Interchange'
        assert app.session_state.origin_source == 'automatic'
        assert 'latitude' not in app.session_state.location_diagnostics
