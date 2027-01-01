from verifact.links import find_citations


def pairs(text):
    return [(c.sentence, c.url) for c in find_citations(text).citations]


def test_markdown_link_keeps_its_words_and_brackets_in_the_url():
    assert pairs("Uber raised fares [in 2023](https://a.com/x_(y)). Next one.") == [
        ("Uber raised fares in 2023.", "https://a.com/x_(y)")]


def test_bare_link_drops_the_full_stop():
    assert pairs("Fares rose 5% (https://a.com/p.html).") == [("Fares rose 5%.", "https://a.com/p.html")]


def test_link_after_the_full_stop_belongs_to_that_sentence():
    assert pairs("Fact one is true. (https://a.com) Next thing.") == [("Fact one is true.", "https://a.com")]


def test_numbered_references_are_resolved_and_missing_ones_reported():
    text = "Riders fell 5%.[1] Profits rose [2][9].\n\n[1] Title https://c.com/1\n2. Other https://d.com/2."
    assert pairs(text) == [("Riders fell 5%.", "https://c.com/1"), ("Profits rose.", "https://d.com/2")]
    assert find_citations(text).dead_markers == ["[9]"]


def test_see_and_source_lines_point_at_the_previous_sentence():
    assert pairs("It cost $3.50 more. See https://b.com.") == [("It cost $3.50 more.", "https://b.com")]
    assert pairs("Fares rose. Source: [NYT](https://n.com)") == [("Fares rose.", "https://n.com")]


def test_abbreviations_do_not_end_a_sentence():
    assert pairs("The U.S. Census says 5 (https://x.com).") == [("The U.S. Census says 5.", "https://x.com")]


def test_ordinary_numbered_list_is_not_a_reference_list():
    assert pairs("1. Fares rose https://z.com\n2. Profits fell https://y.com") == [
        ("Fares rose", "https://z.com"), ("Profits fell", "https://y.com")]


def test_previous_sentence_is_kept_as_context():
    c = find_citations("Uber grew fast. It doubled revenue (https://a.com).").citations[0]
    assert c.context == "Uber grew fast."


def test_ai_markers_are_dead():
    draft = find_citations("Fares rose【71†L55-L64】.")
    assert draft.citations == [] and draft.dead_markers == ["【71†L55-L64】"]


def test_passages_rebuild_the_draft_with_its_links_and_dead_markers():
    draft = find_citations("# Fares\n\nFares rose【7†L1】. Profits fell (https://a.com). See https://b.com.\n\n- Riders left [9]")
    assert [(p.text, p.block, p.kind, p.links, p.dead) for p in draft.passages] == [
        ("Fares", 0, "heading", [], []),
        ("Fares rose.", 1, "text", [], ["【7†L1】"]),
        ("Profits fell.", 1, "text", [0, 1], []),
        ("Riders left", 2, "item", [], ["[9]"])]
