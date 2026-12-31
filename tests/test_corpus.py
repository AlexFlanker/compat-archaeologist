"""The raw corpus for long-context answers: every file in, the answer key out, and quotes checked against the files."""

from __future__ import annotations

import pytest

from archaeologist import corpus
from archaeologist.config import OUT_DIR


@pytest.fixture(autouse=True)
def _needs_output():
    if not (OUT_DIR / "shoplog" / "tco.json").exists():
        pytest.skip("run the pipeline first")


def test_corpus_holds_the_raw_files_and_never_the_answer_key():
    built = corpus.build("shoplog")
    paths = {item["path"] for item in built["files"]}
    assert "out/shoplog/tco.json" in paths and "out/shoplog/runs.json" in paths
    assert "probes/shoplog.json" in paths and "assumptions.yaml" in paths
    assert not any(path.endswith("RULES.md") for path in paths)
    text = corpus.render(built)
    assert '<file path="out/shoplog/tco.json">' in text
    assert len(text) < corpus.MAX_CHARS


def test_quotes_are_checked_against_the_named_file():
    built = {"profile": "x", "files": [
        {"path": "a.json", "text": '{\n  "probe_id": "F4.txn-abort-rollback",\n  "verdict": "result_diff",\n  "detail": {"source": 10, "target": 8}\n}'},
        {"path": "b.md", "text": "Stay on MongoDB for ShopLog for now."},
    ]}
    quotes = [
        {"file": "a.json", "quote": '"probe_id": "F4.txn-abort-rollback"'},            # exact
        {"file": "a.json", "quote": '"verdict":"result_diff" ... "target": 8'},       # whitespace differs, ellipsis between spans
        {"file": "b.md", "quote": "Stay on MongoDB for ShopLog"},                      # prefix of a line
        {"file": "b.md", "quote": '"probe_id": "F4.txn-abort-rollback"'},             # right text, wrong file
        {"file": "a.json", "quote": '"target": 9'},                                    # invented
        {"file": "docs/RULES.md", "quote": "anything"},                                # file not in corpus
    ]
    kept, dropped = corpus.check_quotes(built, quotes)
    assert [item["quote"] for item in kept] == [quotes[0]["quote"], quotes[1]["quote"], quotes[2]["quote"]]
    assert len(dropped) == 3


def test_a_quote_made_only_of_ellipses_is_dropped():
    built = {"profile": "x", "files": [{"path": "a.md", "text": "hello world"}]}
    kept, dropped = corpus.check_quotes(built, [{"file": "a.md", "quote": "..."}, {"file": "a.md", "quote": ""}])
    assert kept == [] and len(dropped) == 2


def test_json_unicode_escapes_in_the_file_match_the_literal_character():
    built = {"profile": "x", "files": [{"path": "t.json", "text": '{"evidence": "silent \\u00b7 rewrite 160 h"}'}]}
    kept, dropped = corpus.check_quotes(built, [{"file": "t.json", "quote": '"evidence": "silent · rewrite 160 h"'}])
    assert len(kept) == 1 and dropped == []
