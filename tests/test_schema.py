import pytest

from verifact.schema import Claim


def test_attributed_claim_needs_a_source():
    with pytest.raises(ValueError):
        Claim(id="c1", text="Surge activates when riders outnumber drivers.",
              stance="attributed", source_span="...")


def test_asserted_claim_must_not_name_a_source():
    with pytest.raises(ValueError):
        Claim(id="c1", text="UberX charges per minute.", stance="asserted",
              source_span="...", attributed_to="Uber's website")


def test_empty_text_is_rejected():
    with pytest.raises(ValueError):
        Claim(id="c1", text="   ", stance="asserted", source_span="...")


def test_valid_attributed_claim_round_trips():
    c = Claim(id="c1", text="Surge activates when riders outnumber drivers.",
              stance="attributed", source_span="...", attributed_to="Uber's website")
    assert c.to_dict()["attributed_to"] == "Uber's website"
