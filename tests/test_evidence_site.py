"""The evidence site renders what the pipeline wrote and reruns one probe on demand."""

from __future__ import annotations

import json
import socket
import sys
import threading
import time

import pytest

from archaeologist.config import OUT_DIR
from archaeologist.evidence_site import build, pages, serve

PROFILE = "shoplog"


@pytest.fixture(scope="module")
def ctx():
    if not (OUT_DIR / PROFILE / "runs.json").exists():
        pytest.skip(f"run the pipeline first: out/{PROFILE}/runs.json is missing")
    return build.load_context(PROFILE)


def _shape(**kw):
    base = {"features": ["F1"], "different": 0, "target_errors": 0, "ranking_only": False}
    base.update(kw)
    return base


def _features(verdict="equal", probes=True):
    return {"F1": {"verdict": verdict, "probes": [{"probe_id": "p", "verdict": verdict}] if probes else []}}


def _wait(challenges, job):
    for _ in range(200):
        state = challenges.status(job)
        if state["status"] != "running":
            return state
        time.sleep(0.02)
    return state


def test_shape_colour_red_on_probe_result_diff():
    assert pages.shape_colour(_shape(), _features("result_diff"), []) == "red"
    assert pages.shape_colour(_shape(different=2), _features(), []) == "red"
    assert pages.shape_colour(_shape(target_errors=1), _features(), []) == "red"
    assert pages.shape_colour(_shape(different=2, ranking_only=True), _features(), []) == "green"


def test_shape_colour_yellow_on_inferred_or_no_probe():
    items = [{"feature": "F1", "status": "INFERRED"}]
    assert pages.shape_colour(_shape(), _features(), items) == "yellow"
    assert pages.shape_colour(_shape(), _features(probes=False), []) == "yellow"


def test_shape_colour_green_otherwise():
    items = [{"feature": "F1", "status": "OBSERVED"}]
    assert pages.shape_colour(_shape(), _features(), items) == "green"


def test_render_all_has_one_finding_per_probe(ctx):
    rendered = build.render_all(PROFILE, live=False)
    assert sum(1 for k in rendered if k.startswith("findings/")) == len(ctx["runs"]["probes"])
    for name in ("index.html", "querylog.html", "planted.html", "strategy.html", "static.css"):
        assert name in rendered


def test_static_build_shows_cli_instead_of_button(ctx):
    rendered = build.render_all(PROFILE, live=False)
    page = next(v for k, v in rendered.items() if k.startswith("findings/"))
    assert "python -m archaeologist.probe_runner --probe" in page and "<button" not in page
    live = next(v for k, v in build.render_all(PROFILE, live=True).items() if k.startswith("findings/"))
    assert "<button" in live and "<script>" in live


def test_overview_tiles_cite_files(ctx):
    rendered = build.render_all(PROFILE, live=False)
    assert "out/shoplog/mutation_test.json" in rendered["index.html"]
    assert "out/shoplog/runs.json" in rendered["index.html"]


def test_missing_history_says_no_earlier_runs(ctx):
    probe_id = ctx["runs"]["probes"][0]["probe_id"]
    page = pages.render_finding({**ctx, "history": []}, probe_id, live=False)
    assert "No earlier runs recorded" in page


def test_finding_history_rows_come_from_history(ctx):
    probe_id = ctx["runs"]["probes"][0]["probe_id"]
    history = [{"run_id": "r-old", "strategy_version": "v000", "verdicts": {probe_id: "error"}}]
    page = pages.render_finding({**ctx, "history": history}, probe_id, live=False)
    assert "r-old" in page and "No earlier runs recorded" not in page


def test_load_context_tolerates_missing_files(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")
    empty = build.load_context("nothing")
    assert empty["runs"] is None and empty["history"] == [] and empty["strategy_versions"] == {}
    assert empty["provenance"] is None


class _FakeClient:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def test_challenge_uses_own_namespaces(monkeypatch):
    seen = {}
    monkeypatch.setattr(serve, "diff_probe", lambda s, t, p, namespaces: seen.update(ns=namespaces) or {"verdict": "equal"})
    monkeypatch.setattr(serve, "source_client", _FakeClient)
    monkeypatch.setattr(serve, "target_client", _FakeClient)
    monkeypatch.setattr(serve, "_load_probe", lambda profile, probe_id: {"probe_id": probe_id})
    challenges = serve.Challenges()
    job = challenges.start("T.txn_abort", serve.default_runner)
    assert _wait(challenges, job)["status"] == "done"
    assert seen["ns"] == ("chs", "cht")


def test_challenge_closes_both_clients_even_when_the_rerun_fails(monkeypatch):
    clients = [_FakeClient(), _FakeClient()]
    monkeypatch.setattr(serve, "source_client", lambda: clients[0])
    monkeypatch.setattr(serve, "target_client", lambda: clients[1])
    monkeypatch.setattr(serve, "_load_probe", lambda profile, probe_id: {"probe_id": probe_id})

    def boom(*args, **kwargs):
        raise RuntimeError("engine went away")

    monkeypatch.setattr(serve, "diff_probe", boom)
    with pytest.raises(RuntimeError):
        serve.default_runner("T.txn_abort")
    assert all(client.closed for client in clients)


def test_taken_port_exits_with_a_message(monkeypatch, capsys):
    taken = socket.socket()
    taken.bind(("127.0.0.1", 0))
    taken.listen()
    port = taken.getsockname()[1]
    monkeypatch.setattr(serve.build, "render_all", lambda profile, live: {})
    monkeypatch.setattr(sys, "argv", ["serve", "--port", str(port)])
    try:
        with pytest.raises(SystemExit) as stopped:
            serve.main()
    finally:
        taken.close()
    assert stopped.value.code == 1
    captured = capsys.readouterr()
    assert f"port {port} in use; pass --port" in captured.out + captured.err
    assert "Traceback" not in captured.out + captured.err


def test_second_start_for_running_probe_returns_same_job():
    challenges = serve.Challenges()
    gate = threading.Event()
    first = challenges.start("p", lambda pid: gate.wait(2) and {"verdict": "equal"})
    assert challenges.start("p", lambda pid: {"verdict": "other"}) == first
    assert challenges.start("q", lambda pid: {"verdict": "equal"}) != first
    gate.set()
    assert _wait(challenges, first)["status"] == "done"
    assert challenges.start("p", lambda pid: {"verdict": "equal"}) != first


def test_live_finding_has_elements_the_poller_updates(ctx):
    probe_id = ctx["runs"]["probes"][0]["probe_id"]
    page = pages.render_finding(ctx, probe_id, live=True)
    for element in ('id="verdict"', 'id="difference"', 'id="compare-body"', 'id="challenge-status"'):
        assert element in page
    assert ".catch(" in page and "className" in page


def test_challenge_status_transitions():
    challenges = serve.Challenges()
    gate = threading.Event()
    job = challenges.start("p", lambda pid: gate.wait(2) and {"verdict": "equal"})
    assert challenges.status(job) == {"status": "running"}
    gate.set()
    assert _wait(challenges, job) == {"status": "done", "result": {"verdict": "equal"}}
    assert challenges.status("nope") == {"status": "unknown"}
    assert _wait(challenges, challenges.start("p", lambda pid: 1 / 0))["status"] == "error"


def test_overview_tiles_sum_shapes_and_show_unseen_only():
    runs = {
        "run_id": "R", "probes": [{"probe_id": "F1.a", "feature_id": "F1", "verdict": "equal"}],
        "replay": {"reads": {
            "shapes": [{"replayed": 10, "equal": 9, "different": 1, "target_errors": 0},
                       {"replayed": 5, "equal": 5, "different": 0, "target_errors": 2}],
            "unseen_only": {"shapes": 2, "replayed": 7, "equal": 6, "different": 1, "errors": 0},
        }},
    }
    clean = {"total": 30, "post_seal": 8, "checked_pre_seal": 22, "unchecked": 0}
    html = pages.render_overview({"profile": "shoplog", "runs": runs, "mutation": None, "roster": None, "provenance": clean})
    assert "Recorded reads replayed" in html
    assert "14 equal, 1 different, 2 target errors" in html
    assert "Replayed on operations the model never saw" in html
    assert "6 equal, 1 different, 0 errors" in html and "replay.reads.unseen_only" in html


def test_strategy_page_marks_unmeasured_rows():
    measured = {"version": "v004", "parent": "v000", "decision": "rolled_back", "train_catch": 6, "heldout_catch": 3,
                "false_flips_max": 0, "invalid_probes": 0, "probes": 30, "reason": "no gain", "measured": True}
    copied = {**measured, "version": "v006", "heldout_catch": 4, "reason": "generation failed: X", "measured": False}
    legacy = {key: value for key, value in measured.items() if key != "measured"}
    html = pages.render_strategy({"roster": {"active": "v000", "history": [measured, copied, legacy]}, "strategy_versions": {}})
    rows = html.split("<tr>")[2:5]
    assert "<td>3</td>" in rows[0] and "not measured" not in rows[0]
    assert rows[1].count("<td>not measured</td>") == 5 and "<td>4</td>" not in rows[1]
    assert "not measured" not in rows[2]


HOSTILE = "../../escape/x y"


def _hostile_ctx():
    result = {"probe_id": HOSTILE, "feature_id": "F1", "verdict": "result_diff", "source": {"steps": []}, "target": {"steps": []}}
    mutation = {"summary": {"caught": 1, "planted": 1, "flaky": 0, "train": {"caught": 1, "planted": 1}, "heldout": {"caught": 0, "planted": 0},
                            "false_flips_max": 0, "invalid_probes_max": 0},
                "mutants": [{"id": "m", "split": "train", "feature_ids": ["F1"], "description": "d", "caught": True, "flaky": False, "caught_by": [HOSTILE]}]}
    return {"profile": "shoplog", "runs": {"run_id": "R", "probes": [result], "replay": {"reads": {"shapes": []}}}, "ledger": None,
            "heldout": None, "provenance": None, "mutation": mutation, "history": [], "probes": [], "roster": None,
            "strategy_versions": {}, "catalog": []}


def test_finding_path_keeps_safe_characters_only():
    assert pages.finding_path("X:graphLookup.graph-lookup_1") == "findings/X:graphLookup.graph-lookup_1.html"
    assert pages.finding_path(HOSTILE) == "findings/.._.._escape_x_y.html"


def test_hostile_probe_id_cannot_escape_the_site(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "load_context", lambda profile: _hostile_ctx())
    out = tmp_path / "site"
    names = build.write("shoplog", out)
    assert "findings/.._.._escape_x_y.html" in names
    assert all((out / name).resolve().is_relative_to(out.resolve()) for name in names)
    assert not (tmp_path / "escape").exists()
    assert 'href="findings/.._.._escape_x_y.html"' in (out / "index.html").read_text()
    assert 'href="findings/.._.._escape_x_y.html"' in (out / "planted.html").read_text()


@pytest.fixture
def site():
    """A live server on a free port with one finding page; yields (port, runner calls)."""
    from http.server import ThreadingHTTPServer

    calls = []
    rendered = {pages.finding_path(HOSTILE): "<p>page</p>", "index.html": "<p>index</p>"}
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve.make_handler(rendered, serve.Challenges(), lambda probe_id: calls.append(probe_id) or {"verdict": "equal"}))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], calls
    finally:
        server.shutdown()
        server.server_close()


def _request(port: int, path: str, method: str = "GET", headers: dict | None = None) -> tuple[int, bytes]:
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    request = Request(f"http://127.0.0.1:{port}/{path}", method=method, data=b"" if method == "POST" else None, headers=headers or {})
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, error.read()


def _challenge_path() -> str:
    from urllib.parse import quote

    return f"api/challenge/{quote(HOSTILE, safe='')}"


def test_challenge_endpoint_finds_a_sanitised_page(site):
    port, calls = site
    status, body = _request(port, _challenge_path(), "POST", {serve.CHALLENGE_HEADER: "1"})
    assert status == 200 and json.loads(body)["job_id"]


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "LOCALHOST"])
def test_site_answers_its_own_host_names(site, host):
    port, calls = site
    assert _request(port, "index.html", headers={"Host": f"{host}:{port}"})[0] == 200
    origin = {"Origin": f"http://{host.lower()}:{port}"}
    assert _request(port, _challenge_path(), "POST", {"Host": f"{host}:{port}", serve.CHALLENGE_HEADER: "1", **origin})[0] == 200


@pytest.mark.parametrize("host", ["evil.example:{port}", "127.0.0.1:1", "localhost", "evil.example"])
def test_foreign_host_is_refused_for_pages_and_challenges(site, host):
    port, calls = site
    header = {"Host": host.format(port=port)}
    assert _request(port, "index.html", headers=header)[0] == 403
    assert _request(port, _challenge_path(), "POST", {**header, serve.CHALLENGE_HEADER: "1"})[0] == 403
    assert calls == []


def test_challenge_without_the_site_header_is_refused(site):
    port, calls = site
    # What a cross-site form or no-cors fetch can send: no custom header, a plain text body.
    assert _request(port, _challenge_path(), "POST", {"Content-Type": "text/plain"})[0] == 403
    assert _request(port, _challenge_path(), "POST", {serve.CHALLENGE_HEADER: "yes"})[0] == 403
    assert calls == []


def test_challenge_from_a_foreign_origin_is_refused(site):
    port, calls = site
    status, _ = _request(port, _challenge_path(), "POST", {serve.CHALLENGE_HEADER: "1", "Origin": "http://evil.example"})
    assert status == 403 and calls == []


def test_live_page_sends_the_challenge_header():
    assert f"'{serve.CHALLENGE_HEADER}': '1'" in pages.POLLER


def _unseen_runs():
    return {"run_id": "R", "probes": [], "replay": {"reads": {"shapes": [], "unseen_only": {"shapes": 1, "replayed": 3, "equal": 3, "different": 0, "errors": 0}}}}


def test_overview_tile_makes_no_unseen_claim_when_probes_predate_the_seal():
    mixed = {"total": 2, "post_seal": 0, "checked_pre_seal": 0, "unchecked": 2}
    html = pages.render_overview({"profile": "lite", "runs": _unseen_runs(), "mutation": None, "roster": None, "provenance": mixed})
    assert "Replayed on the sealed slice (2 probes predate the seal, unchecked)" in html
    assert "never saw" not in html
    assert "3 equal, 0 different, 0 errors" in html


def test_overview_tile_makes_no_unseen_claim_without_provenance():
    html = pages.render_overview({"profile": "lite", "runs": _unseen_runs(), "mutation": None, "roster": None})
    assert "never saw" not in html and "Replayed on the sealed slice" in html


def test_load_context_computes_probe_provenance(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")
    (tmp_path / "out" / "p").mkdir(parents=True)
    (tmp_path / "probes").mkdir()
    (tmp_path / "out" / "p" / "heldout.json").write_text('{"created": "2026-11-09T08:30:31+00:00", "heldout_shape_ids": []}')
    (tmp_path / "probes" / "p.json").write_text(
        '[{"probe_id": "a", "generated_at": "2026-11-09T09:00:00+00:00", "prompt_guarded": true}, {"probe_id": "b"}]'
    )
    assert build.load_context("p")["provenance"] == {"total": 2, "post_seal": 1, "checked_pre_seal": 0, "unchecked": 1}


def test_planted_and_strategy_pages_call_the_four_a_validation_set():
    ctx = _hostile_ctx()
    ctx["mutation"]["mutants"].append({"id": "v", "split": "heldout", "feature_ids": ["F1"], "description": "d", "caught": True, "flaky": False, "caught_by": []})
    ctx["roster"] = {"active": "v005", "notes": ["Order of events: first run missed one."], "history": [
        {"version": "v005", "parent": "v000", "decision": "adopted", "train_catch": 6, "heldout_catch": 4, "reason": "heldout_catch 3 -> 4", "measured": True},
        {"version": "v004", "parent": "v000", "decision": "rolled_back", "train_catch": 6, "heldout_catch": 3, "reason": "no held-out or train gain", "measured": True},
    ]}
    planted = pages.render_planted(ctx)
    assert "<td>validation</td>" in planted and ">heldout<" not in planted
    assert "not a blind test" in planted and "Order of events: first run missed one." in planted
    strategy_page = pages.render_strategy(ctx)
    assert "<th>validation_catch</th>" in strategy_page and "<th>heldout_catch</th>" not in strategy_page
    assert "validation_catch 3 -&gt; 4" in strategy_page and "no validation or train gain" in strategy_page
    assert "held-out" not in strategy_page and "Order of events" in strategy_page
    overview = pages.render_overview(ctx)
    assert "validation 0/0 (chose the strategy, so not blind)" in overview and "held-out 0/0" not in overview


def test_engine_only_finding_is_marked_on_its_page_and_the_overview():
    ctx = _hostile_ctx()
    ctx["engine_only"] = {HOSTILE: {"feature": "F1", "status": "not_sent_by_app", "step": "two ids", "missing": ["$[<identifier>] x2 in one update"]}}
    page = pages.render_finding(ctx, HOSTILE)
    assert "Engine-level finding: this app never sends the command at step <code>two ids</code>" in page
    assert "<code>$[&lt;identifier&gt;] x2 in one update</code>" in page and "does not count it as a blocking gap" in page
    assert "(engine-level, not sent by this app)" in pages.render_overview(ctx)
    del ctx["engine_only"]
    assert "Engine-level" not in pages.render_finding(ctx, HOSTILE)


def test_load_context_reads_engine_only_probes_from_the_cost_model(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")
    (tmp_path / "out" / "p").mkdir(parents=True)
    exposure = {"engine_only": True, "probes": {"F3.a": {"status": "not_sent_by_app", "step": "s", "missing": ["x"]}}}
    gaps = [{"feature": "F3", "engine_only": True, "app_exposure": exposure}, {"feature": "F4", "engine_only": False, "app_exposure": {"probes": {"F4.a": {}}}}]
    (tmp_path / "out" / "p" / "tco.json").write_text(json.dumps({"targets": {"FerretDB": {"gaps": gaps}}}))
    assert build.load_context("p")["engine_only"] == {"F3.a": {"feature": "F3", "status": "not_sent_by_app", "step": "s", "missing": ["x"]}}
