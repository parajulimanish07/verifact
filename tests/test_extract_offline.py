"""Tests for the parts of extract.py that need no API key."""
from pathlib import Path

from verifact.extract import _clean, find_citation_markers

EXCERPT = Path(__file__).resolve().parent.parent / "evals/golden/uber_excerpt.md"


def test_finds_all_fabricated_citation_markers():
    markers = find_citation_markers(EXCERPT.read_text())
    assert len(markers) == 5


def test_clean_text_has_no_markers():
    assert find_citation_markers("Uber launched in Sydney in 2012 [3].") == []


def test_attributed_without_source_is_downgraded_to_asserted():
    c = _clean({"text": "x happens", "stance": "attributed", "source_span": "s"}, 1)
    assert c.stance == "asserted" and c.attributed_to is None


def test_asserted_with_source_drops_the_source():
    c = _clean({"text": "x", "stance": "asserted", "attributed_to": "Bob",
                "source_span": "s"}, 1)
    assert c.attributed_to is None


def test_hedge_is_preserved():
    c = _clean({"text": "UberX charges cents per km", "stance": "asserted",
                "hedge": "might", "source_span": "s"}, 3)
    assert c.hedge == "might" and c.id == "c003"


def test_extract_builds_claims_from_provider_output(monkeypatch):
    """extract() turns whatever the provider returns into clean Claims."""
    from verifact import extract as ex

    fake = [
        {"text": "Uber built DeepETT.", "stance": "asserted", "source_span": "s1"},
        {"text": "Surge needs more riders than drivers.", "stance": "attributed",
         "attributed_to": "Uber's website", "source_span": "s2"},
    ]
    monkeypatch.setattr(ex, "ask_json", lambda *args: {"claims": fake})
    claims = ex.extract("any text", provider="gemini")
    assert [c.id for c in claims] == ["c001", "c002"]
    assert claims[1].attributed_to == "Uber's website"


def test_schema_is_accepted_by_gemini_config():
    """The JSON schema must be valid for Gemini's structured output."""
    import pytest
    types = pytest.importorskip("google.genai.types")
    from verifact.extract import SYSTEM, TOOL

    cfg = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        response_mime_type="application/json",
        response_json_schema=TOOL["input_schema"],
    )
    assert cfg.response_mime_type == "application/json"
