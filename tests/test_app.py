import pytest
from fastapi.testclient import TestClient

import app as site
from verifact.check import MAX_LINKS, check_draft
from verifact.fetch import Page, Unreadable
from verifact.judge import Judgement


def fake_fetch(url):
    if "dead" in url:
        raise Unreadable("This page doesn't exist (error 404).")
    if "odd" in url:
        raise RuntimeError("boom")
    return Page(url, "Title", "text")


def fake_judge(sentence, page, context):
    if "crash" in sentence:
        raise RuntimeError("quota")
    return Judgement("supported", "ok", "text")


def run(text):
    return check_draft(text, fetch=fake_fetch, judge=fake_judge)


def test_one_bad_link_does_not_lose_the_others():
    out = run("Good one https://a.com\n\nGone https://dead.com\n\nOdd https://odd.com\n\nWill crash https://b.com")
    assert [r["verdict"] for r in out["results"]] == ["supported", "unreadable", "unreadable", "error"]


def test_extra_links_are_counted_not_dropped_silently():
    out = run("\n\n".join(f"Fact {i} https://a.com/{i}" for i in range(MAX_LINKS + 3)))
    assert len(out["results"]) == MAX_LINKS and out["skipped"] == 3


@pytest.fixture
def client(monkeypatch):
    site.recent.clear()
    monkeypatch.setenv(site.KEY_NAME, "test")
    monkeypatch.setattr(site, "check_draft", run)
    return TestClient(site.app)


def test_page_loads(client):
    assert "Does the source really say that?" in client.get("/").text


def test_check(client):
    out = client.post("/api/check", json={"text": "Good https://a.com"}).json()
    assert out["results"][0]["verdict"] == "supported"


def test_missing_key_is_explained(client, monkeypatch):
    monkeypatch.delenv(site.KEY_NAME)
    assert client.post("/api/check", json={"text": "Good https://a.com"}).status_code == 503


def test_draft_without_links_needs_no_key(client, monkeypatch):
    monkeypatch.delenv(site.KEY_NAME)
    assert client.post("/api/check", json={"text": "No links"}).json()["results"] == []


def test_too_long_and_too_many(client):
    assert client.post("/api/check", json={"text": "x" * 20_001}).status_code == 422
    codes = [client.post("/api/check", json={"text": "Good https://a.com"}).status_code for _ in range(11)]
    assert codes == [200] * 10 + [429]
