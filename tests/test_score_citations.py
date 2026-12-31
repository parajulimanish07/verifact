from score_citations import FOLDER, load, summarise
from verifact.judge import VERDICTS


def test_cases_are_well_formed():
    cases = load()
    assert len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        assert c["verdict"] in VERDICTS and (FOLDER / c["page"]).exists() and c["labelled_by"]


def test_false_comfort_is_counted():
    cases = [{"id": "a", "verdict": "supported"}, {"id": "b", "verdict": "contradicted"},
             {"id": "c", "verdict": "partly"}]
    r = summarise(cases, {"a": "supported", "b": "supported", "c": "contradicted"})
    assert (r["correct"], r["false_comfort"], r["not_supported"]) == (1, 1, 2)
