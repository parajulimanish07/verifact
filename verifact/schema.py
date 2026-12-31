"""What a claim is.

The whole pipeline depends on this definition being right, so it lives alone
in one small file. Everything downstream — retrieval, verification, scoring —
consumes Claim objects and nothing else.
"""

from dataclasses import dataclass, asdict
from typing import Literal, Optional

# A claim is either asserted by the document itself, or attributed to someone.
# This distinction matters more than it looks. "Uber's take rate rose to 42%"
# and "a Columbia researcher found Uber's take rate rose to 42%" are different
# claims: the first is checkable against the world, the second is checkable
# against what that researcher actually published. Conflating them is how
# fact-checkers produce wrong verdicts.
Stance = Literal["asserted", "attributed"]


@dataclass
class Claim:
    id: str
    text: str
    """The claim, rewritten to stand alone. No pronouns, no 'this', no
    'the company' — a reader who has not seen the document must be able to
    check it."""

    stance: Stance
    source_span: str
    """The sentence(s) in the document this came from, verbatim. Needed so a
    human can audit whether the rewrite changed the meaning."""

    attributed_to: Optional[str] = None
    """Who the document credits, when stance is 'attributed'. None otherwise."""

    hedge: Optional[str] = None
    """Hedging language the source used ('might', 'reportedly', 'up to').
    Dropping a hedge turns a soft claim into a hard one and makes the
    verification wrong, so it is preserved rather than normalised away."""

    def __post_init__(self):
        if self.stance == "attributed" and not self.attributed_to:
            raise ValueError(f"{self.id}: attributed claim needs attributed_to")
        if self.stance == "asserted" and self.attributed_to:
            raise ValueError(f"{self.id}: asserted claim must not name a source")
        if not self.text.strip():
            raise ValueError(f"{self.id}: empty claim text")

    def to_dict(self) -> dict:
        return asdict(self)
