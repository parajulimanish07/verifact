"""Pair every link in a draft with the sentence it is supposed to back up.

Handles three ways people cite:
    [text](https://...)          markdown links
    https://...                  bare links
    a claim [3]  +  a list line "[3] Some title https://..."

Also reports citations that lead nowhere: AI markers such as 【71†L55-L64】 and
numbers like [3] that have no matching entry in the list.
"""

import re
from dataclasses import dataclass, field
from typing import List

from .extract import find_citation_markers

URL = r"https?://[^\s<>\"'\]]+"
MARKDOWN = re.compile(r"\[([^\]]+)\]\((https?://[^\s()]*(?:\([^\s()]*\)[^\s()]*)*)(?:\s+\"[^\"]*\")?\)")
REFERENCE_LINE = re.compile(r"^\s*(?:\[(\d{1,3})\]:?|(\d{1,3})[.)])\s+(.*)$")
NUMBER = re.compile(r"\[(\d{1,3})\](?!\()")
NEW_BLOCK = re.compile(r"^\s*(?:[-*+]\s+|\d{1,3}[.)]\s+|#{1,6}\s+|\[\d{1,3}\]:?\s+|>\s*)")

# While splitting sentences, each link is swapped for ⟦n⟧ so that the dots
# inside a URL are not mistaken for the end of a sentence.
SLOT = re.compile(r"⟦(\d+)⟧")
ABBREVIATION = r"(?<!\b[A-Z]\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bNo\.)(?<!\bvs\.)(?<!\bSt\.)"
SENTENCE_END = re.compile(r"(?<=[.!?])" + ABBREVIATION + r"((?:[\"')\]]|\s*\(?⟦\d+⟧\)?)*)\s+(?=[\"'(\[]?[A-Z0-9⟦])")

# "See https://..." and "Source: ..." only point at the sentence before them.
POINTER = re.compile(r"^\W*(?:sources?\s*:.{0,80}|(?:see|sources?|via|link|ref|references?|read more|more)(?: (?:here|also|more|this))?\W*)$", re.I)


@dataclass
class Citation:
    sentence: str
    url: str
    context: str = ""
    """The sentence before, so the judge can tell who "they" or "it" is."""


@dataclass
class Passage:
    """One sentence of the draft, so the website can show the draft marked up."""
    text: str
    block: int
    """Sentences with the same number belong to the same paragraph."""
    kind: str = "text"
    """text, heading or item (a list item)"""
    links: List[int] = field(default_factory=list)
    """Positions in Draft.citations."""
    dead: List[str] = field(default_factory=list)


@dataclass
class Draft:
    citations: List[Citation] = field(default_factory=list)
    passages: List[Passage] = field(default_factory=list)
    dead_markers: List[str] = field(default_factory=list)


def _trim_url(url: str) -> str:
    """Drop punctuation that belongs to the sentence, not to the link."""
    while url:
        if url[-1] in ".,;:!?*_":
            url = url[:-1]
        elif url[-1] == ")" and url.count(")") > url.count("("):
            url = url[:-1]
        else:
            break
    return url


def _blocks(text: str) -> List[str]:
    """Split into paragraphs, list items and headings, undoing hard wraps."""
    blocks, current = [], []
    for line in text.splitlines():
        if not line.strip() or NEW_BLOCK.match(line):
            if current:
                blocks.append(" ".join(current))
            current = []
        if line.strip():
            current.append(line.strip())
    if current:
        blocks.append(" ".join(current))
    return blocks


def _take_references(blocks: List[str]):
    """Separate the reference list from the prose. Returns (prose, {number: url})."""
    has_numbers = any(NUMBER.search(b) and not REFERENCE_LINE.match(b) for b in blocks)
    prose, references = [], {}
    for block in blocks:
        match = REFERENCE_LINE.match(block)
        url = re.search(URL, match.group(3)) if match else None
        # "1. Uber said ... https://..." is a normal list item unless the draft
        # cites by number somewhere else.
        if url and (match.group(1) or has_numbers):
            references[match.group(1) or match.group(2)] = _trim_url(url.group(0))
        else:
            prose.append(block)
    return prose, references


def _sentences(block: str) -> List[str]:
    parts = SENTENCE_END.sub(lambda m: m.group(1) + "\n", block).split("\n")
    sentences = []
    for part in parts:
        # A link sitting alone after the full stop belongs to that sentence.
        if sentences and not re.search(r"\w", SLOT.sub("", part)):
            sentences[-1] += " " + part
        elif part.strip():
            sentences.append(part.strip())
    return sentences


def find_citations(text: str) -> Draft:
    draft = Draft(dead_markers=find_citation_markers(text))
    prose, references = _take_references(_blocks(text))
    previous = ""

    for number, block in enumerate(prose):
        kind = ("heading" if block.startswith("#") else
                "item" if re.match(r"(?:[-*+]|\d{1,3}[.)])\s", block) else "text")
        urls, labels = [], []  # a dead marker takes a slot too, as url None

        def slot(url, label=""):
            urls.append(url)
            labels.append(label)
            return f"⟦{len(urls) - 1}⟧"

        def bare(match):
            url = _trim_url(match.group(0))
            return slot(url) + match.group(0)[len(url):]

        def numbered(match):
            if match.group(1) in references:
                return slot(references[match.group(1)])
            draft.dead_markers.append(match.group(0))
            return dead(match)

        def dead(match):
            markers[len(urls)] = match.group(0)
            return slot(None)

        markers = {}
        block = re.sub(r"【[^】]*】|\[\d+†[^\]]*\]", dead, block)
        block = NEW_BLOCK.sub("", block)
        block = MARKDOWN.sub(lambda m: slot(m.group(2), m.group(1)), block)
        block = re.sub(URL, bare, block)
        block = NUMBER.sub(numbered, block)

        for raw in _sentences(block):
            found = [int(n) for n in SLOT.findall(raw)]
            # Put link text back, drop everything else that was only a link.
            sentence = SLOT.sub(lambda m: labels[int(m.group(1))], raw)
            sentence = re.sub(r"\((?:source|see|via)?:?\s*\)|\*\*|__|`", "", sentence)
            sentence = re.sub(r"\s+([.,;:!?])", r"\1", re.sub(r"\s+", " ", sentence)).strip(" ,")
            if not re.search(r"\w", sentence):
                continue
            if POINTER.match(sentence) and previous:
                sentence, context = previous, ""
            else:
                context = previous
                draft.passages.append(Passage(sentence, number, kind))
            passage = draft.passages[-1]
            passage.dead += [markers[n] for n in found if n in markers]
            for url in dict.fromkeys(urls[n] for n in found if urls[n]):
                passage.links.append(len(draft.citations))
                draft.citations.append(Citation(sentence, url, context))
            previous = sentence
    return draft
