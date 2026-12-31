from verifact.fetch import Page
from verifact.judge import judge, quote_is_real

PAGE = Page("https://a.com", "Fares", "Uber’s take rate rose to 42% in 2023 — a record.\nDrivers were unhappy.")


def answer(**kwargs):
    return lambda *args: {"reason": "r", "quote": "", **kwargs}


def test_real_quote_keeps_the_verdict():
    j = judge("s", PAGE, ask=answer(verdict="supported", quote="Uber's take rate rose to 42% in 2023 - a record"))
    assert j.verdict == "supported"


def test_invented_quote_is_not_trusted():
    for verdict in ("supported", "partly", "contradicted"):
        j = judge("s", PAGE, ask=answer(verdict=verdict, quote="take rate rose to 52% in 2023"))
        assert j.verdict == "unclear" and j.quote == ""


def test_missing_quote_is_not_trusted():
    assert judge("s", PAGE, ask=answer(verdict="supported")).verdict == "unclear"


def test_not_in_source_needs_no_quote():
    assert judge("s", PAGE, ask=answer(verdict="not_in_source")).verdict == "not_in_source"


def test_not_in_source_is_unclear_when_the_page_was_cut():
    cut = Page("", "", PAGE.text, truncated=True)
    assert judge("s", cut, ask=answer(verdict="not_in_source")).verdict == "unclear"


def test_unknown_verdict_is_unclear():
    assert judge("s", PAGE, ask=answer(verdict="maybe")).verdict == "unclear"


def test_quote_can_cross_lines_but_numbers_must_match():
    assert quote_is_real("a record. Drivers were unhappy", PAGE.text)
    assert not quote_is_real("rose to 4.2% in 2023", PAGE.text)
