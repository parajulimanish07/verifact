import pytest

from verifact import llm


def test_gemini_rate_limit_becomes_quota_reached(monkeypatch):
    genai = pytest.importorskip("google.genai")
    from google.genai import errors

    class Client:
        def __init__(self, **kwargs):
            self.models = self

        def generate_content(self, **kwargs):
            raise errors.ClientError(429, {"error": {"message": "too many", "status": "RESOURCE_EXHAUSTED"}})

    monkeypatch.setattr(genai, "Client", Client)
    with pytest.raises(llm.QuotaReached):
        llm.ask_json("s", "p", {}, provider="gemini")
