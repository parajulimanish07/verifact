"""The whole job: a draft goes in, one result per cited link comes out."""

import logging
from concurrent.futures import ThreadPoolExecutor

from .fetch import Unreadable, fetch
from .judge import judge
from .links import find_citations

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

    def decide(citation):
        result = {"sentence": citation.sentence, "url": citation.url, "title": "", "quote": ""}
        page = pages[citation.url]
        if isinstance(page, Unreadable):
            return {**result, "verdict": "unreadable", "reason": str(page)}
        result["title"] = page.title
        try:
            answer = judge(citation.sentence, page, citation.context)
        except Exception:  # model error: quota, network, malformed JSON
            log.exception("the model call failed")
            return {**result, "verdict": "error",
                    "reason": "The AI model didn't respond. Try again in a minute."}
        return {**result, "verdict": answer.verdict, "reason": answer.reason,
                "quote": answer.quote}

    with ThreadPoolExecutor(max_workers=5) as pool:
        urls = list(dict.fromkeys(c.url for c in todo))
        pages = dict(zip(urls, pool.map(read, urls)))
        results = list(pool.map(decide, todo))

    return {"results": results,
            "dead_markers": draft.dead_markers,
            "skipped": len(draft.citations) - len(todo)}
