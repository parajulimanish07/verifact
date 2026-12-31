from verifact.fetch import Page
from verifact import judge as j_module
from verifact.judge import Item, excerpt, quote_is_real

PAGE = Page("https://a.com", "Fares", "Uber’s take rate rose to 42% in 2023 — a record.\nDrivers were unhappy.")


def answer(**kwargs):
    return lambda *args: {"answers": [{"id": 1, "reason": "r", "quote": "", **kwargs}]}


def judge(sentence, page, ask):
    return j_module.judge([Item(sentence, page)], ask=ask)[0]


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


def test_many_sentences_use_one_request_and_keep_their_order():
    other = Page("https://b.com", "Other", "Bananas are yellow fruit.")
    calls = []

    def ask(system, prompt, schema):
        calls.append(prompt)
        return {"answers": [  # out of order, and item 3 is missing
            {"id": 2, "reason": "", "quote": "Bananas are yellow", "verdict": "supported"},
            {"id": 1, "reason": "", "quote": "", "verdict": "not_in_source"}]}

    out = j_module.judge([Item("a", PAGE), Item("b", other), Item("c", PAGE)], ask=ask)
    assert [j.verdict for j in out] == ["not_in_source", "supported", "unclear"]
    assert len(calls) == 1 and calls[0].count("Drivers were unhappy") == 1


def test_a_quote_from_a_different_page_is_not_trusted():
    other = Page("https://b.com", "Other", "Bananas are yellow fruit.")
    ask = lambda *a: {"answers": [
        {"id": 1, "reason": "", "quote": "Bananas are yellow", "verdict": "supported"},
        {"id": 2, "reason": "", "quote": "Bananas are yellow", "verdict": "supported"}]}
    out = j_module.judge([Item("a", PAGE), Item("b", other)], ask=ask)
    assert [j.verdict for j in out] == ["unclear", "supported"]


def test_long_pages_keep_the_relevant_part():
    text = "\n".join(["Intro"] + ["filler words here"] * 500 + ["Lumbini is the birthplace"] + ["more filler"] * 500)
    short = excerpt(text, ["Lumbini is a birthplace"], 300)
    assert "Lumbini is the birthplace" in short and len(short) <= 300
