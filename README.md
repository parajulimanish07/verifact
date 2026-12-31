# verifact

Paste a draft that has links in it. verifact opens each link and tells you
whether the page really says what the sentence claims.

I built it after an AI tool wrote me a confident article about Uber's pricing.
Five of its citations pointed nowhere, and checking the rest by hand was slow.

## What you get for each link

| Result | Meaning |
|---|---|
| The source says this | Everything in the sentence is on the page |
| The source says only part of this | A detail is missing, or the sentence is stronger than the page |
| The source says something different | The page disagrees |
| The source doesn't say this | The page doesn't mention it |
| Couldn't open the source | Dead link, login wall, PDF, or blocked |
| Couldn't decide | The AI's answer failed a check, so it isn't shown |

It also lists citations that lead nowhere, such as `【71†L55-L64】` or a `[9]`
with no entry in the reference list.

## How it works

```
draft → find links → open each page → judge → results
        links.py     fetch.py         judge.py
```

1. **`links.py`** pairs each link with its sentence. No AI involved.
2. **`fetch.py`** opens the page and strips it down to readable text.
3. **`judge.py`** asks an AI model to compare the sentence with the page.
4. **`check.py`** runs the steps for the whole draft. **`app.py`** is the website.

Three decisions matter most:

**The AI has to show its evidence.** It must copy the exact words that decided
the answer, and ordinary code checks those words are really on the page. If they
aren't, the answer is thrown away. This catches invented quotes. It does not
catch a real quote that the AI has misunderstood.

**One AI request per draft.** The first version sent one request per link and hit
the free limit after about five links. Now every sentence is judged in a single
request, and long pages are cut to their most relevant parts.

**Links are treated as hostile.** The server opens addresses typed by strangers,
so a link could try to reach private machines behind it. Every address,
including every redirect, must be public, and the connection goes to the exact
address that was checked.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env          # paste a free Gemini key from aistudio.google.com/apikey
uvicorn app:app --reload --env-file .env
```

Then open http://localhost:8000.

To put it online, import this repo in Vercel and add `GEMINI_API_KEY` under
Environment Variables. Vercel finds `app.py` by itself.

## How accurate is it?

**Not measured yet.** `evals/citations/cases.yaml` has 10 starter cases whose
labels were drafted by an AI and still need a person to check them.

```bash
export $(grep -v '^#' .env | xargs)
python evals/score_citations.py --checked
```

It reports accuracy and **false comfort**: how often it said "the source says
this" when the source doesn't. That is the worst mistake, because the reader
stops checking.

## Limits

- It checks the draft against its sources, not against the truth. If the source
  is wrong, the draft can be wrong and still pass.
- It can't read PDFs, pages behind a login, or pages built entirely by JavaScript.
- It checks the first 10 links in a draft.
- The hourly limit per visitor is kept in memory and resets when the server does.

## Similar tools

[citesure](https://pypi.org/project/citesure/) also checks claims against their
cited pages, as a command-line tool and library.
[Loki](https://github.com/Libr-AI/OpenFactVerification) searches the web for
evidence instead of using the draft's own links. verifact is a web page anyone
can use without installing anything.

## Tests

```bash
pip install pytest
pytest -q
```

The tests need no API key and run on every push.

## Also in this repo: claim extraction

The first version aimed to fact-check any document, starting by pulling out every
checkable claim. That stage (`extract.py`, `schema.py`, `evals/run_all.py`) still
works on its own, but the website doesn't use it.
