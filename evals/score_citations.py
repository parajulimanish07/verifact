"""How often does the judge agree with a person?

Usage:
    python evals/score_citations.py              # every case
    python evals/score_citations.py --checked    # only labels a person checked

Two numbers matter most:
    accuracy        how often the verdict matches the label
    false comfort   how often it said "supported" when the label says otherwise.
                    This is the worst mistake: the reader stops checking.
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FOLDER = ROOT / "evals" / "citations"


def load(checked_only: bool = False) -> list:
    cases = yaml.safe_load((FOLDER / "cases.yaml").read_text(encoding="utf-8"))
    return [c for c in cases if not (checked_only and c["labelled_by"] == "claude-draft")]


def summarise(cases: list, answers: dict) -> dict:
    """answers: {case id: verdict}"""
    wrong = [c for c in cases if answers[c["id"]] != c["verdict"]]
    not_supported = [c for c in cases if c["verdict"] != "supported"]
    comfort = [c for c in not_supported if answers[c["id"]] == "supported"]
    return {
        "total": len(cases),
        "correct": len(cases) - len(wrong),
        "wrong": wrong,
        "false_comfort": len(comfort),
        "not_supported": len(not_supported),
    }


def main():
    from verifact.check import MAX_LINKS
    from verifact.fetch import Page
    from verifact.judge import Item, judge
    from verifact.llm import MODEL

    cases = load("--checked" in sys.argv)
    if not cases:
        sys.exit("No cases to score. Check some labels in evals/citations/cases.yaml first.")

    answers, details = {}, {}
    pages = {name: Page("", "", (FOLDER / name).read_text(encoding="utf-8"))
             for name in {c["page"] for c in cases}}
    # Ten at a time, the same as the website, so the score reflects real use.
    results = []
    for start in range(0, len(cases), MAX_LINKS):
        batch = cases[start:start + MAX_LINKS]
        results += judge([Item(c["sentence"], pages[c["page"]]) for c in batch])
    for case, result in zip(cases, results):
        answers[case["id"]], details[case["id"]] = result.verdict, result
        mark = "ok   " if result.verdict == case["verdict"] else "WRONG"
        print(f"{mark} {case['id']:<28} label={case['verdict']:<14} got={result.verdict}")

    r = summarise(cases, answers)
    print(f"\nmodel          {MODEL}")
    print(f"accuracy       {r['correct']}/{r['total']}")
    print(f"false comfort  {r['false_comfort']}/{r['not_supported']}")
    drafts = sum(c["labelled_by"] == "claude-draft" for c in cases)
    if drafts:
        print(f"\n{drafts} of these labels have not been checked by a person. Don't publish this score yet.")
    for case in r["wrong"]:
        d = details[case["id"]]
        print(f"\n{case['id']}\n  sentence: {case['sentence']}\n  reason:   {d.reason}\n  quote:    {d.quote or '-'}")


if __name__ == "__main__":
    main()
