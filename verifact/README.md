# verifact

Takes a document and tells you which of its factual claims actually hold up.

Built because AI writing tools produce confident prose with citations that point
nowhere, and checking it by hand is slow. The test corpus is a real example: an
AI-generated article on Uber's pricing containing five fabricated citation
markers and a claim contradicted by another draft of the same article.

## What it does, eventually

```
document → claims → evidence → verdicts
```

1. **Extract** every checkable factual claim, atomic and self-contained
2. **Retrieve** candidate evidence for each claim from primary sources
3. **Classify** each claim as supported, contradicted, or unverifiable
4. **Report** what a reader should not trust

Stage 1 is built. The rest is not.

## Why claims are harder than they look

Three distinctions do most of the work, and getting them wrong makes every
downstream verdict wrong:

**Asserted vs attributed.** "Uber's take rate rose to 42%" is checked against
the world. "A Columbia study found Uber's take rate rose to 42%" is checked
against what that study published. A pipeline that flattens the second into the
first will mark true statements false.

**Hedges survive.** "UberX might charge a few cents per minute" is not the same
claim as "UberX charges a few cents per minute." Drop the hedge and the
verifier marks it false against any real rate card. Keep it and the honest
verdict is unverifiable.

**Illustrations are not claims.** The article opens with two people seeing $24
and $31. That is a rhetorical device the author invented. Extracting it as fact
means the pipeline goes looking for evidence of an event that never happened.

## Stage 1: extraction

```bash
pip install -r requirements.txt pytest
cp .env.example .env          # paste your free Gemini key from aistudio.google.com/apikey
export $(cat .env | xargs)

python evals/run_all.py       # extract + score every labelled document
```

`run_all.py` caches each document's extraction in `evals/runs/`, so re-scoring
after you fix a label is free. After changing the prompt or model, run
`python evals/run_all.py --fresh`. For the detail on one document:

```bash
python evals/score_extraction.py evals/runs/uber_excerpt.json evals/golden/uber_excerpt.claims.yaml
```

Gemini (free tier, `gemini-3.8-flash`) is the default. To use Claude instead,
set `VERIFACT_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`.

### Labelled documents so far

| Document | What it tests |
|---|---|
| `uber_excerpt` | Sloppy AI-written text: fake citations, a hedged vague claim, attributed claims |
| `uber_article_layer3` | Careful human writing: vivid invented examples and opinions that must *not* become claims |

### What is verified and what is not

The scorer, the schema guards and the citation-marker detector are tested and
working — verified against a fixture with planted failures in
`evals/golden/fixture_extraction.json`. Running that fixture produces:

```
  golden claims      9
  extracted          10
  matched            8   recall 89%
  stance wrong       1
  hedge dropped      1
  non-claims leaked  1
```

Every planted failure was caught. The extraction prompt itself has **not** been
run against the API — that needs your key. Expect to iterate on it.

### Scoring is deliberately crude

Claims are matched by content-word overlap (Jaccard, threshold 0.45). Two claims
meaning the same thing in different words will score as a miss. That is a known
weakness, kept on purpose: a metric you can debug by reading beats an embedding
score you cannot. Every unmatched pair is printed for you to overrule.

When paraphrase misses become the dominant error, replace it with embedding
similarity — and keep the old numbers so you can show the improvement.

## What to do next, in order

1. **Run it.** Add your API key and extract from the Uber excerpt. The first run
   will disagree with the golden set somewhere interesting.

2. **Argue with the golden set.** It is my labelling, not yours, and it is
   already known to be incomplete — the fixture run surfaced a real claim I
   missed ("the app sums predicted segment times to produce an initial ETA").
   Your judgement is the ground truth. Fix it.

3. **Widen the corpus.** Add the rest of both Uber documents, then your own
   Medium drafts, then something adversarial — a press release, a paper
   abstract. Target 15 labelled documents before trusting any number.

4. **Only then move to stage 2.** Retrieval is more fun than labelling. Doing it
   before extraction is solid means building verification on sand.

### Stage 1 is done when

- Recall above 90% across at least 10 labelled documents
- Zero non-claims leaked on the golden set
- Stance correct on every attributed claim
- You can state the failure mode that costs you the most recall

## Tests and CI

```bash
pip install -r requirements.txt pytest
pytest -q
```

Fifteen offline tests cover the claim schema guards, the fabricated-citation
detector, stance and hedge normalisation, and the scorer (it must catch every
failure planted in `evals/golden/fixture_extraction.json`). None need an API
key. GitHub Actions runs them on every push (`.github/workflows/ci.yml`).

## Layout

```
verifact/schema.py       what a claim is — the contract everything else uses
verifact/extract.py      extraction prompt, tool schema, citation-marker check
evals/golden/            labelled documents; the reference answers
evals/score_extraction.py  recall, stance, hedge and precision checks
scripts/run_extract.py   CLI
```

## Cost

Extraction runs on a small model by default. The Uber excerpt is roughly 500
tokens in, 1,500 out — fractions of a cent per document. Stage 6 adds proper
cost tracking; until then it is not worth optimising.
