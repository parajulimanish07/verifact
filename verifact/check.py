"""The whole job: a draft goes in, one result per cited link comes out."""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from .fetch import Unreadable, fetch
from .judge import Item, judge
from .links import find_citations
from .llm import QuotaReached

MAX_LINKS = 10
log = logging.getLogger("verifact")


def check_draft(text: str, fetch=fetch, judge=judge) -> dict:
    draft = find_citations(text)
    todo = draft.citations[:MAX_LINKS]

    def read(url):
        try:
            return fetch(url)
        except Unreadable as problem:
            return problem
        except Exception:  # one odd page must not lose the other results
            log.exception("could not read a page")
            return Unreadable("Something went wrong opening this page.")

    with ThreadPoolExecutor(max_workers=5) as pool:
        urls = list(dict.fromkeys(c.url for c in todo))
        pages = dict(zip(urls, pool.map(read, urls)))

    readable = [c for c in todo if not isinstance(pages[c.url], Unreadable)]
    failure = ""
    judged = {}
    if readable:
        try:
            answers = judge([Item(c.sentence, pages[c.url], c.context) for c in readable])
            judged = {id(c): a for c, a in zip(readable, answers)}
        except QuotaReached:
            log.exception("quota reached")
            failure = ("The free AI quota is used up for now. Try again in a minute. "
                       "If it still fails, it resets within a day.")
        except Exception as problem:  # network, timeout, malformed JSON
            log.exception("the model call failed")
            code = getattr(problem, "code", None)
            detail = f" (error {code})" if isinstance(code, int) else ""
            failure = f"The AI model didn't respond{detail}. Try again in a minute."

    results = []
    for c in todo:
        page = pages[c.url]
        result = {"sentence": c.sentence, "url": c.url, "title": "", "quote": ""}
        if isinstance(page, Unreadable):
            result.update(verdict="unreadable", reason=str(page))
        elif failure:
            result.update(title=page.title, verdict="error", reason=failure)
        else:
            a = judged[id(c)]
            result.update(title=page.title, verdict=a.verdict, reason=a.reason, quote=a.quote)
        results.append(result)

    return {"results": results,
            "passages": [asdict(p) for p in draft.passages],
            "dead_markers": draft.dead_markers,
            "skipped": len(draft.citations) - len(todo)}
