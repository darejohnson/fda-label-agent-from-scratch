"""Unit tests for the openFDA tools.

The network is replaced by a fake, so these tests are fast, free and give the same result every run.
"""

import pytest
import requests

import tools


class FakeResponse:
    """Stands in for requests.Response: just the parts our tools read."""

    def __init__(self, status_code: int, payload: dict | None = None):
        self.status_code = status_code
        self.ok = status_code < 400
        self._payload = payload or {}

    def json(self) -> dict:
        return self._payload


@pytest.fixture
def fake_get(monkeypatch):
    """Replace requests.get with a fake. Returns a function to set what the fake responds with."""
    calls = []

    def set_response(response):
        def fake(url, params=None, timeout=None):
            calls.append({"url": url, "params": params})
            if isinstance(response, Exception):
                raise response
            return response

        monkeypatch.setattr(tools.requests, "get", fake)
        return calls

    return set_response


ADVIL_LABEL = {
    "set_id": "abc-123",
    "id": "metadata-not-a-section",
    "openfda": {"brand_name": ["Advil", "Advil"], "generic_name": ["IBUPROFEN"]},
    "warnings": ["Allergy alert: ibuprofen may cause a severe allergic reaction."],
    "purpose": ["Pain reliever/fever reducer"],
}


# --- search_drug_label ---

def test_search_returns_matches_with_expected_shape(fake_get):
    fake_get(FakeResponse(200, {"results": [ADVIL_LABEL]}))

    result = tools.search_drug_label("Advil")

    assert result["status"] == "success"
    match = result["matches"][0]
    assert match["brand_name"] == "Advil"  # duplicate names collapsed
    assert match["generic_name"] == "IBUPROFEN"
    assert match["set_id"] == "abc-123"
    assert set(match["sections"]) == {"warnings", "purpose"}  # metadata keys excluded


def test_search_handles_label_without_openfda_block(fake_get):
    fake_get(FakeResponse(200, {"results": [{"set_id": "x", "warnings": ["..."]}]}))

    match = tools.search_drug_label("anything")["matches"][0]

    assert match["brand_name"] == ""
    assert match["generic_name"] == ""


def test_search_queries_brand_or_generic_name(fake_get):
    calls = fake_get(FakeResponse(200, {"results": []}))

    tools.search_drug_label("ibuprofen")

    query = calls[0]["params"]["search"]
    assert 'openfda.brand_name:"ibuprofen"' in query
    assert 'openfda.generic_name:"ibuprofen"' in query
    assert calls[0]["url"] == tools.OPENFDA_URL


def test_search_unknown_drug_returns_error(fake_get):
    fake_get(FakeResponse(404))

    result = tools.search_drug_label("zyxquor")

    assert result["status"] == "error"
    assert "zyxquor" in result["message"]


def test_search_server_error_returns_error(fake_get):
    fake_get(FakeResponse(500))

    result = tools.search_drug_label("aspirin")

    assert result == {"status": "error", "message": "openFDA returned HTTP 500."}


def test_search_network_failure_returns_error_instead_of_crashing(fake_get):
    fake_get(requests.ConnectionError("network down"))

    result = tools.search_drug_label("aspirin")

    assert result["status"] == "error"
    assert "network down" in result["message"]


# --- get_label_section ---

def test_get_section_returns_text(fake_get):
    fake_get(FakeResponse(200, {"results": [ADVIL_LABEL]}))

    result = tools.get_label_section("abc-123", "warnings")

    assert result["status"] == "success"
    assert result["text"].startswith("Allergy alert")
    assert result["truncated"] is False


def test_get_section_truncates_long_text(fake_get):
    long_label = {**ADVIL_LABEL, "warnings": ["x" * (tools.MAX_SECTION_CHARS + 500)]}
    fake_get(FakeResponse(200, {"results": [long_label]}))

    result = tools.get_label_section("abc-123", "warnings")

    assert len(result["text"]) == tools.MAX_SECTION_CHARS
    assert result["truncated"] is True


def test_get_section_invalid_name_lists_valid_sections(fake_get):
    fake_get(FakeResponse(200, {"results": [ADVIL_LABEL]}))

    result = tools.get_label_section("abc-123", "made_up_section")

    assert result["status"] == "error"
    assert set(result["available_sections"]) == {"warnings", "purpose"}


@pytest.mark.parametrize("response", [FakeResponse(404), FakeResponse(200, {"results": []})])
def test_get_section_unknown_set_id_returns_error(fake_get, response):
    fake_get(response)

    result = tools.get_label_section("not-a-real-id", "warnings")

    assert result["status"] == "error"
    assert "not-a-real-id" in result["message"]


# --- Live API (opt in with: uv run pytest -m integration) ---

@pytest.mark.integration
def test_live_search_finds_ibuprofen():
    result = tools.search_drug_label("ibuprofen")

    assert result["status"] == "success"
    assert result["matches"]
