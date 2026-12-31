"""Extract and score every labelled document in evals/golden/.

For each <name>.md with a <name>.claims.yaml next to it, runs extraction
(cached in evals/runs/<name>.json so re-scoring is free) and prints one line
per document plus totals. Use --fresh to ignore the cache after changing the
prompt or model.

Usage:
    python evals/run_all.py            # use cached runs where they exist
    python evals/run_all.py --fresh    # re-run extraction for every document
"""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from score_extraction import score  # noqa: E402

GOLDEN = ROOT / "evals" / "golden"
RUNS = ROOT / "evals" / "runs"


def extracted_for(doc: Path, fresh: bool) -> list:
    cache = RUNS / f"{doc.stem}.json"
    if cache.exists() and not fresh:
        return json.loads(cache.read_text())
    from verifact.extract import extract, to_json

    claims = extract(doc.read_text())
    RUNS.mkdir(exist_ok=True)
    cache.write_text(to_json(claims))
    return json.loads(cache.read_text())


def main():
    fresh = "--fresh" in sys.argv
    docs = sorted(p for p in GOLDEN.glob("*.md")
                  if (GOLDEN / f"{p.stem}.claims.yaml").exists())
    if not docs:
        sys.exit("No labelled documents found in evals/golden/.")

    totals = {"total": 0, "found": 0, "stance": 0, "hedge": 0, "leaked": 0, "extras": 0}
    print(f"\n{'document':<28}{'recall':>8}{'stance':>8}{'hedge':>7}{'leaked':>8}{'extras':>8}")
    for doc in docs:
        golden_doc = yaml.safe_load((GOLDEN / f"{doc.stem}.claims.yaml").read_text())
        r = score(extracted_for(doc, fresh), golden_doc)
        totals["total"] += r["total"]
        totals["found"] += len(r["found"])
        totals["stance"] += len(r["stance_errors"])
        totals["hedge"] += len(r["hedge_errors"])
        totals["leaked"] += len(r["leaked"])
        totals["extras"] += len(r["extras"])
        print(f"{doc.stem:<28}{r['recall']:>8.0%}{len(r['stance_errors']):>8}"
              f"{len(r['hedge_errors']):>7}{len(r['leaked']):>8}{len(r['extras']):>8}")

    overall = totals["found"] / totals["total"] if totals["total"] else 0
    print("-" * 67)
    print(f"{'ALL (' + str(len(docs)) + ' docs)':<28}{overall:>8.0%}{totals['stance']:>8}"
          f"{totals['hedge']:>7}{totals['leaked']:>8}{totals['extras']:>8}")
    print("\nFor detail on one document:")
    print("  python evals/score_extraction.py evals/runs/<name>.json evals/golden/<name>.claims.yaml\n")


if __name__ == "__main__":
    main()
