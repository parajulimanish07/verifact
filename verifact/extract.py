"""Turn a document into a list of checkable claims.

This is stage 1 of the pipeline and the part everything else inherits. If
extraction misses a claim, nothing downstream can verify it. If extraction
invents one, the pipeline confidently checks something the author never said.
"""

import json
import re
from typing import List

from .llm import MODEL, PROVIDER, ask_json
from .schema import Claim

SYSTEM = """You extract checkable factual claims from documents.

A claim qualifies only if a diligent researcher could look it up and decide
whether it holds. Extract:
- statements of fact about the world, past or present
- numbers, dates, quantities, rankings, names
- statements about what a named party said, found, or did

Do NOT extract:
- opinions, predictions, or value judgements ("this is the most interesting part")
- the author's framing, rhetorical questions, or instructions to the reader
- analogies and illustrations used to explain something
- vague statements with no checkable content ("several things happen")

Rules for each claim you extract:

1. ATOMIC. One assertion per claim. A sentence containing three facts becomes
   three claims.

2. SELF-CONTAINED. Rewrite so it can be checked by someone who has not read the
   document. Resolve every pronoun and every "the company" / "this system" /
   "they" to the actual named entity. If you cannot work out what a reference
   points to, skip the claim rather than guessing.

3. STANCE. Decide whether the document asserts the claim itself, or attributes
   it to someone. "Uber's take rate rose to 42%" is asserted. "A Columbia study
   found Uber's take rate rose to 42%" is attributed to that study. Never
   collapse an attributed claim into an asserted one — they are checked against
   different things.

4. PRESERVE HEDGES. If the source says "might", "reportedly", "up to",
   "roughly", "appears to", record that hedge. Do not strengthen a soft claim
   into a hard one, and do not add hedging the source did not use.

5. QUOTE THE SOURCE. Give the verbatim sentence or sentences the claim came
   from, so a human can audit your rewrite.

Extract every qualifying claim. Missing one is worse than including a
borderline one, because nothing downstream can recover a claim you dropped."""

TOOL = {
    "name": "record_claims",
    "description": "Record the checkable claims found in the document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "claims": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {
                            "type": "string",
                            "description": "The atomic, self-contained claim.",
                        },
                        "stance": {
                            "type": "string",
                            "enum": ["asserted", "attributed"],
                        },
                        "attributed_to": {
                            "type": "string",
                            "description": "Who the document credits. Omit when stance is asserted.",
                        },
                        "hedge": {
                            "type": "string",
                            "description": "Hedging language used by the source, if any.",
                        },
                        "source_span": {
                            "type": "string",
                            "description": "Verbatim sentence(s) the claim came from.",
                        },
                    },
                    "required": ["text", "stance", "source_span"],
                },
            }
        },
        "required": ["claims"],
    },
}


def _clean(raw: dict, index: int) -> Claim:
    stance = raw.get("stance", "asserted")
    attributed_to = (raw.get("attributed_to") or "").strip() or None
    hedge = (raw.get("hedge") or "").strip() or None

    # The model occasionally marks a claim attributed but leaves the source
    # blank, or names a source on an asserted claim. Rather than crash the run,
    # normalise to the stance the evidence supports.
    if stance == "attributed" and not attributed_to:
        stance = "asserted"
    if stance == "asserted":
        attributed_to = None

    return Claim(
        id=f"c{index:03d}",
        text=raw["text"].strip(),
        stance=stance,
        attributed_to=attributed_to,
        hedge=hedge,
        source_span=raw.get("source_span", "").strip(),
    )


def extract(document: str, model: str = MODEL, provider: str = PROVIDER) -> List[Claim]:
    """Extract claims from a document. Raises if the API call fails."""
    answer = ask_json(SYSTEM, document, TOOL["input_schema"], model, provider)
    raw_claims = answer.get("claims", [])
    return [_clean(c, i + 1) for i, c in enumerate(raw_claims)]


def find_citation_markers(document: str) -> List[str]:
    """Find citation markers that point nowhere.

    Some AI writing tools emit markers like 【71†L55-L64】 or [3] that look like
    references but resolve to nothing a reader can follow. They are not claims,
    so extraction ignores them — but they are exactly what a reader needs
    warning about, so we count them separately.
    """
    patterns = [
        r"【[^】]*†[^】]*】",   # 【71†L55-L64】
        r"\[\d+†[^\]]*\]",     # [71†L55-L64]
    ]
    found = []
    for pattern in patterns:
        found.extend(re.findall(pattern, document))
    return found


def to_json(claims: List[Claim]) -> str:
    return json.dumps([c.to_dict() for c in claims], indent=2)
