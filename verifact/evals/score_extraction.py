"""Score extracted claims against the hand-labelled golden set.

Matching is token overlap, not semantics. Two claims that mean the same thing
in different words will score as a miss. That is a known weakness and it is
deliberate for now: a crude metric you understand beats an embedding score you
cannot debug. Every unmatched pair is printed so you can overrule it by eye.

Usage:
    python evals/score_extraction.py extracted.json evals/golden/uber_excerpt.claims.yaml
"""

import json
import re
import sys
from pathlib import Path

import yaml

# Words carrying no distinguishing content. Overlap on these inflates every
# score, so they are removed before comparing.
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "at", "by", "for", "with", "from", "into",
    "and", "or", "but", "that", "this", "these", "those", "it", "its",
    "as", "can", "could", "will", "would", "may", "might", "so", "than",
    "when", "there", "their", "they", "which", "has", "have", "had",
}

MATCH_THRESHOLD = 0.45


def tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if w not in STOPWORDS}


def overlap(a: str, b: str) -> float:
    """Jaccard similarity over content words."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def best_match(target: str, candidates: list) -> tuple:
    """Return (index, score) of the closest candidate, or (None, 0.0)."""
    best_i, best_score = None, 0.0
    for i, c in enumerate(candidates):
        score = overlap(target, c["text"])
        if score > best_score:
            best_i, best_score = i, score
    return best_i, best_score


def score(extracted: list, golden_doc: dict) -> dict:
    """Compare extracted claims with one labelled document. Returns the details."""
    golden = golden_doc["claims"]

    matched_extracted = set()
    found, missed, stance_errors, hedge_errors = [], [], [], []

    for g in golden:
        i, score = best_match(g["text"], extracted)
        if i is None or score < MATCH_THRESHOLD:
            missed.append(g)
            continue

        matched_extracted.add(i)
        e = extracted[i]
        found.append((g, e, score))

        if e.get("stance") != g.get("stance", "asserted"):
            stance_errors.append((g, e))

        # A hedge in the golden set must survive extraction. Extra hedging that
        # the source did not use is also wrong, but less damaging, so it is not
        # counted here — it shows up in the pair listing.
        if g.get("hedge") and not e.get("hedge"):
            hedge_errors.append((g, e))

    extras = [e for i, e in enumerate(extracted) if i not in matched_extracted]

    # Anything from the non_claims list that got extracted is a precision
    # failure: the extractor turned illustration or opinion into a checkable
    # assertion.
    leaked = []
    for nc in golden_doc.get("non_claims", []):
        i, score = best_match(nc["text"], extracted)
        if i is not None and score >= MATCH_THRESHOLD:
            leaked.append((nc, extracted[i], score))

    total = len(golden)
    return {
        "total": total, "extracted": len(extracted), "found": found,
        "missed": missed, "stance_errors": stance_errors,
        "hedge_errors": hedge_errors, "leaked": leaked, "extras": extras,
        "recall": len(found) / total if total else 0.0,
    }


def report(r: dict) -> None:
    total, found, missed = r["total"], r["found"], r["missed"]
    stance_errors, hedge_errors = r["stance_errors"], r["hedge_errors"]
    leaked, extras, recall = r["leaked"], r["extras"], r["recall"]
    extracted = [None] * r["extracted"]

    print(f"\n{'=' * 60}")
    print(f"  golden claims      {total}")
    print(f"  extracted          {len(extracted)}")
    print(f"  matched            {len(found)}   recall {recall:.0%}")
    print(f"  missed             {len(missed)}")
    print(f"  unmatched extras   {len(extras)}")
    print(f"  stance wrong       {len(stance_errors)}")
    print(f"  hedge dropped      {len(hedge_errors)}")
    print(f"  non-claims leaked  {len(leaked)}")
    print(f"{'=' * 60}\n")

    if missed:
        print("MISSED — extraction did not find these:")
        for g in missed:
            print(f"  [{g['id']}] {g['text'].strip()}")
        print()

    if stance_errors:
        print("STANCE WRONG — asserted/attributed confused:")
        for g, e in stance_errors:
            print(f"  [{g['id']}] expected {g.get('stance')}, got {e.get('stance')}")
            print(f"           {e['text']}")
        print()

    if hedge_errors:
        print("HEDGE DROPPED — source hedging was lost:")
        for g, e in hedge_errors:
            print(f"  [{g['id']}] expected hedge '{g['hedge']}'")
            print(f"           {e['text']}")
        print()

    if leaked:
        print("NON-CLAIMS LEAKED — these should not have been extracted:")
        for nc, e, score in leaked:
            print(f"  {e['text']}")
            print(f"    why not a claim: {nc['reason'].strip()}")
        print()

    if extras:
        print("UNMATCHED EXTRAS — review by hand. Each is either a real claim")
        print("missing from the golden set, or something invented:")
        for e in extras:
            print(f"  - {e['text']}")
        print()


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    extracted = json.loads(Path(sys.argv[1]).read_text())
    golden_doc = yaml.safe_load(Path(sys.argv[2]).read_text())
    report(score(extracted, golden_doc))


if __name__ == "__main__":
    main()
