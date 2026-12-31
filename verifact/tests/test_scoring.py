"""The scorer must catch every failure planted in the fixture."""
import subprocess
import sys
from pathlib import Path

from score_extraction import overlap

ROOT = Path(__file__).resolve().parent.parent


def test_overlap_ignores_stopwords():
    assert overlap("the price of the trip", "price trip") == 1.0


def test_overlap_of_unrelated_text_is_zero():
    assert overlap("hexagon grid", "battery level") == 0.0


def run_fixture() -> str:
    result = subprocess.run(
        [sys.executable, str(ROOT / "evals/score_extraction.py"),
         str(ROOT / "evals/golden/fixture_extraction.json"),
         str(ROOT / "evals/golden/uber_excerpt.claims.yaml")],
        capture_output=True, text=True, check=True,
    )
    return result.stdout


def test_fixture_scores_match_planted_failures():
    out = run_fixture()
    assert "recall 89%" in out
    assert "stance wrong       1" in out
    assert "hedge dropped      1" in out
    assert "non-claims leaked  1" in out
    assert "[g003]" in out  # the deliberately missed claim
