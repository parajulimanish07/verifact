"""The website: one page and one endpoint. Vercel finds `app` here by itself.

Run it on your own computer with:  uvicorn app:app --reload
"""

import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from verifact.check import check_draft
from verifact.links import find_citations
from verifact.llm import PROVIDER

PAGE = (Path(__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
KEY_NAME = {"gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}.get(PROVIDER, "")

# A light brake on one visitor using up the free AI quota. It lives in memory,
# so it resets when the server restarts; it is not a security control.
CHECKS_PER_HOUR = 10
recent = defaultdict(deque)

app = FastAPI(title="verifact", docs_url=None, redoc_url=None, openapi_url=None)


class Draft(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


def too_many(visitor: str, now: float) -> bool:
    times = recent[visitor]
    while times and now - times[0] > 3600:
        times.popleft()
    if len(times) >= CHECKS_PER_HOUR:
        return True
    times.append(now)
    return False


app.mount("/fonts", StaticFiles(directory=Path(__file__).parent / "web" / "fonts"))


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE


@app.post("/api/check")
def check(body: Draft, request: Request):
    if not find_citations(body.text).citations:
        return check_draft(body.text)  # nothing to look up, so no AI is used
    if not os.environ.get(KEY_NAME):
        raise HTTPException(503, "The checker isn't set up yet: its AI key is missing.")
    if too_many(request.client.host if request.client else "unknown", time.time()):
        raise HTTPException(429, "That's a lot of checks. Try again in an hour.")
    return check_draft(body.text)
