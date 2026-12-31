"""Extract claims from a document and write them to JSON.

Usage:
    python scripts/run_extract.py evals/golden/uber_excerpt.md extracted.json
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from verifact.extract import extract, find_citation_markers, to_json


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)

    source = Path(sys.argv[1])
    out = Path(sys.argv[2])
    document = source.read_text()

    markers = find_citation_markers(document)
    if markers:
        print(f"warning: {len(markers)} citation markers point nowhere:")
        for m in sorted(set(markers)):
            print(f"  {m}")
        print()

    claims = extract(document)
    out.write_text(to_json(claims))

    asserted = sum(1 for c in claims if c.stance == "asserted")
    print(f"{len(claims)} claims ({asserted} asserted, {len(claims) - asserted} attributed)")
    print(f"written to {out}")


if __name__ == "__main__":
    main()
