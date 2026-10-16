import json
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from src.ai_preferences import ParsedTravelRequest, fallback_parse, parse_travel_request


@pytest.fixture(autouse=True)
def no_live_api(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.mark.parametrize("text,destination,needs", [
    ("I want to go to Stepping Hill Hospital", "Stepping Hill Hospital", (False, False, False, False)),
    ("Take me to Stepping Hill Hospital but I can't walk very far", "Stepping Hill Hospital", (True, False, False, False)),
    ("I want to go to Merseyway and I'd rather not change buses", "Merseyway Shopping Centre", (False, True, False, False)),
    ("Take me to Stockport station. I use a wheelchair", "Stockport railway station", (False, False, True, True)),
    ("I struggle with stairs", None, (False, False, True, False)),
    ("I want to go to Stepping Hill Hospital, but I can’t walk very far and I don’t want to change buses.",
     "Stepping Hill Hospital", (True, True, False, False)),
])
def test_all_requested_phrases_offline(text, destination, needs):
    parsed = parse_travel_request(text)
    assert parsed.destination == destination
    assert (parsed.minimise_walking, parsed.minimise_changes, parsed.step_free, parsed.wheelchair_accessible) == needs
    assert not parsed.used_ai


@pytest.mark.parametrize("phrase,field", [
    ("can't walk far", "minimise_walking"), ("cannot walk far", "minimise_walking"),
    ("less walking", "minimise_walking"), ("no changes", "minimise_changes"),
    ("don't want to change", "minimise_changes"), ("avoid changing", "minimise_changes"),
    ("stairs", "step_free"), ("step free", "step_free"), ("no steps", "step_free"),
    ("wheelchair", "wheelchair_accessible"),
])
def test_obvious_need_only_phrases_are_not_destinations(phrase, field):
    parsed = fallback_parse(phrase)
    assert getattr(parsed, field)
    assert parsed.destination is None


def test_missing_key_does_not_call_ai_or_require_sdk(monkeypatch):
    monkeypatch.setitem(sys.modules, "openai", None)
    with patch("src.ai_preferences._interpret_with_ai") as api:
        assert parse_travel_request("Merseyway").destination == "Merseyway Shopping Centre"
        api.assert_not_called()


def test_api_failure_uses_same_fallback(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    with patch("src.ai_preferences._interpret_with_ai", side_effect=RuntimeError("Offline")):
        parsed = parse_travel_request("Take me to Stepping Hill Hospital but I cannot walk far")
    assert parsed.destination == "Stepping Hill Hospital" and parsed.minimise_walking and not parsed.used_ai


def test_ai_can_interpret_phrasing_beyond_the_fallback(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    text = "I'd like to visit Marple Library; long walks leave me exhausted"
    assert not fallback_parse(text).minimise_walking
    with patch("src.ai_preferences._interpret_with_ai", return_value=ParsedTravelRequest("Marple Library", minimise_walking=True, used_ai=True)):
        parsed = parse_travel_request(text)
    assert parsed.destination == "Marple Library" and parsed.minimise_walking and parsed.used_ai


def test_ai_cannot_remove_obvious_access_needs_or_override_known_destination(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    with patch("src.ai_preferences._interpret_with_ai", return_value=ParsedTravelRequest("Wrong destination", used_ai=True)):
        parsed = parse_travel_request("Take me to Stockport station. I use a wheelchair")
    assert parsed.destination == "Stockport railway station"
    assert parsed.wheelchair_accessible and parsed.step_free


def test_ai_wheelchair_detection_implies_step_free(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    with patch("src.ai_preferences._interpret_with_ai", return_value=ParsedTravelRequest("Marple Library", wheelchair_accessible=True, used_ai=True)):
        assert parse_travel_request("Marple Library").step_free


@pytest.mark.parametrize("text,destination", [
    ("From Stepping Hill Hospital to Home", "Home"),
    ("Take me to Silver Birch Care Home", "Silver Birch Care Home"),
    ("Take me to St Mary's Church but I need less walking", "St Mary's Church"),
    ("Merseyway please", "Merseyway Shopping Centre"),
])
def test_fallback_does_not_confuse_origin_or_generic_home(text, destination):
    assert fallback_parse(text).destination == destination


@pytest.mark.parametrize("text", ["I don't use a wheelchair", "I do not need step-free access", "I have no trouble with stairs"])
def test_negated_needs_are_not_enabled(text):
    parsed = fallback_parse(text)
    assert not parsed.step_free and not parsed.wheelchair_accessible


def sdk_response(output, status="completed"):
    return {"id": "resp_test", "object": "response", "created_at": 0,
            "status": status, "model": "gpt-4.1-mini",
            "output": [{"id": "msg_test", "type": "message", "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": output, "annotations": []}]}]}


def test_real_installed_sdk_serialises_strict_response_schema_without_network(monkeypatch):
    import httpx2
    from openai import OpenAI

    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4.1-mini")
    payload = {"destination": "Marple Library", "minimise_walking": True,
               "minimise_changes": False, "step_free": False, "wheelchair_accessible": False}
    calls = []
    def handle(request):
        calls.append(json.loads(request.content))
        return httpx2.Response(200, json=sdk_response(json.dumps(payload)))
    def factory(**kwargs):
        assert kwargs["max_retries"] == 0 and kwargs["timeout"] == 3.0
        return OpenAI(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(handle)))
    with patch("openai.OpenAI", side_effect=factory):
        parsed = parse_travel_request("Please take me to Marple Library; long walks tire me out")
    assert parsed.used_ai and parsed.minimise_walking and parsed.destination == "Marple Library"
    assert len(calls) == 1
    body = calls[0]
    assert body["model"] == "gpt-4.1-mini" and body["store"] is False
    assert body["text"]["format"]["strict"] is True
    schema = body["text"]["format"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == set(payload)
    assert "Never generate routes, fares" in body["instructions"]
    assert "tools" not in body


@pytest.mark.parametrize("output,status", [
    ('{"destination": "Merseyway"}', "completed"),
    ('not json', "completed"),
    (json.dumps({"destination": None, "minimise_walking": "true", "minimise_changes": False,
                 "step_free": False, "wheelchair_accessible": False}), "completed"),
    (json.dumps({"destination": "Merseyway", "minimise_walking": False, "minimise_changes": False,
                 "step_free": False, "wheelchair_accessible": False, "fare": "free"}), "completed"),
    (json.dumps({"destination": 42, "minimise_walking": False, "minimise_changes": False,
                 "step_free": False, "wheelchair_accessible": False}), "completed"),
    ('', "incomplete"),
])
def test_invalid_refused_or_incomplete_ai_results_fall_back(monkeypatch, output, status):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(status=status, output_text=output)))
    with patch("openai.OpenAI") as factory:
        factory.return_value.__enter__.return_value = client
        parsed = parse_travel_request("Merseyway")
    assert parsed.destination == "Merseyway Shopping Centre" and not parsed.used_ai


def test_sdk_timeout_is_not_retried_and_does_not_break_the_demo(monkeypatch):
    import httpx2
    from openai import OpenAI

    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-placeholder")
    attempts = []
    def timeout(request):
        attempts.append(1)
        raise httpx2.ReadTimeout("simulated network timeout", request=request)
    def factory(**kwargs):
        return OpenAI(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(timeout)))
    with patch("openai.OpenAI", side_effect=factory):
        parsed = parse_travel_request("Stepping Hill Hospital")
    assert len(attempts) == 1 and not parsed.used_ai
    assert parsed.destination == "Stepping Hill Hospital"
