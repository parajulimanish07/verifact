"""One function for asking a model a question and getting JSON back.

SDKs are imported inside the functions so everything else, including the tests,
runs without an SDK installed or an API key.
"""

import json
import os

PROVIDER = os.environ.get("VERIFACT_PROVIDER", "gemini")
DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash-lite",  # free tier: about 500 requests a day; Flash gets 20
    "anthropic": "claude-haiku-4-5-20251001",
}
MODEL = os.environ.get("VERIFACT_MODEL") or DEFAULT_MODELS.get(PROVIDER)

TIMEOUT_SECONDS = 60


class QuotaReached(Exception):
    """The provider refused because too many requests were made."""


def _gemini(system: str, prompt: str, schema: dict, model: str) -> dict:
    from google import genai
    from google.genai import errors, types

    client = genai.Client(  # reads GEMINI_API_KEY
        http_options=types.HttpOptions(
            timeout=TIMEOUT_SECONDS * 1000,
            # One retry, and only for server trouble: retrying a quota error
            # just uses up more of the quota.
            retry_options=types.HttpRetryOptions(attempts=2, http_status_codes=[500, 502, 503, 504])))
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_json_schema=schema,
                temperature=0,
            ),
        )
    except errors.APIError as problem:
        if problem.code == 429:
            raise QuotaReached(str(problem)) from problem
        raise
    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")
    return json.loads(response.text)


def _anthropic(system: str, prompt: str, schema: dict, model: str) -> dict:
    import anthropic

    client = anthropic.Anthropic(timeout=TIMEOUT_SECONDS)  # reads ANTHROPIC_API_KEY
    try:
        response = client.messages.create(
            model=model,
            max_tokens=8000,
            system=system,
            tools=[{"name": "answer", "description": "Record the answer.", "input_schema": schema}],
            tool_choice={"type": "tool", "name": "answer"},
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.RateLimitError as problem:
        raise QuotaReached(str(problem)) from problem
    for block in response.content:
        if block.type == "tool_use":
            return block.input
    raise RuntimeError("Claude returned no answer.")


CALLERS = {"gemini": _gemini, "anthropic": _anthropic}


def ask_json(system: str, prompt: str, schema: dict,
             model: str = MODEL, provider: str = PROVIDER) -> dict:
    if provider not in CALLERS:
        raise ValueError(f"Unknown provider {provider!r}; use one of {sorted(CALLERS)}")
    return CALLERS[provider](system, prompt, schema, model)
