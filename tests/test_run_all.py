"""run_all scores every labelled document from cached runs, with no API call."""
import json
import shutil

import run_all


def test_run_all_uses_cache_and_totals(tmp_path, monkeypatch, capsys):
    runs = tmp_path / "runs"
    runs.mkdir()
    shutil.copy(run_all.GOLDEN / "fixture_extraction.json", runs / "uber_excerpt.json")
    (runs / "uber_article_layer3.json").write_text(json.dumps([]))
    monkeypatch.setattr(run_all, "RUNS", runs)
    monkeypatch.setattr("sys.argv", ["run_all.py"])

    run_all.main()
    out = capsys.readouterr().out
    assert "uber_excerpt" in out and "89%" in out
    assert "ALL (2 docs)" in out
