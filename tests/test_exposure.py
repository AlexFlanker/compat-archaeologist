"""A difference only blocks when the app sends the command a probe diverged on."""

import json

import pytest

from archaeologist import exposure, subq_client, tco

# Recorded workload, in the profiler's form: one statement per update entry.
REFUND = {
    "op": "update",
    "ns": "shop.orders",
    "command": {
        "q": {"_id": "O1", "status": {"$in": ["delivered"]}},
        "u": {"$set": {"items.$[line].refund_status": "refunded", "items.$[line].refunded_at": 1}, "$inc": {"refund_total": 5}},
        "arrayFilters": [{"line.line_id": {"$in": [1]}, "line.refund_status": "none"}],
        "multi": False,
        "upsert": False,
        "lsid": {"id": "session bookkeeping is ignored"},
    },
}
REVIEW = {"op": "update", "ns": "shop.orders", "command": {"q": {"_id": "O1"}, "u": {"$set": {"items.$[].reviewed_by": "qa"}}}}
READ = {"op": "query", "ns": "shop.orders", "command": {"find": "orders", "filter": {"_id": "O1"}, "$db": "shop"}}
INSERT = {"op": "insert", "ns": "shop.orders", "command": {"insert": "orders", "documents": [{"_id": "O1"}]}}
WORKLOAD = [REFUND, REVIEW, READ, INSERT]


def _command(label, command, **extra):
    return {"op": "command", "label": label, "command_ejson": json.dumps(command), **extra}


def _update(label, set_fields, filters):
    return _command(label, {"update": "o", "updates": [{"q": {"_id": 1}, "u": {"$set": set_fields}, "arrayFilters": filters}]})


SEED = _command("seed", {"insert": "o", "documents": [{"_id": 1, "items": [{"id": "A"}]}]})
READ_BACK = _command("read back", {"find": "o", "filter": {"_id": 1}}, capture=True)
ONE_ID = _update("one identifier", {"items.$[x].a": 1, "items.$[x].b": 2}, [{"x.id": {"$in": ["A"]}}])
TWO_IDS = _update("two identifiers", {"items.$[x].a": 1, "items.$[y].b": 2}, [{"x.id": {"$in": ["A"]}}, {"y.id": {"$in": ["A"]}}])


def _probe(probe_id, *steps):
    return {"probe_id": probe_id, "feature_id": probe_id.split(".")[0], "steps": list(steps)}


@pytest.fixture
def app():
    return exposure.app_signatures(WORKLOAD)


def test_signature_counts_distinct_filtered_identifiers_and_ignores_names_and_values():
    one = exposure.signature("update", {"u": {"$set": {"items.$[line].a": 1, "items.$[line].b": 2}}, "arrayFilters": [{}]})
    renamed = exposure.signature("update", {"u": {"$set": {"lines.$[z].c": "x", "lines.$[z].d": "y"}}, "arrayFilters": [{}]})
    two = exposure.signature("update", {"u": {"$set": {"items.$[a].x": 1, "items.$[b].y": 1}}, "arrayFilters": [{}, {}]})
    assert one == renamed
    assert "$[<identifier>] x1 in one update" in one and "$[<identifier>] x2 in one update" in two
    assert "$[] (all positional)" in exposure.signature("update", {"u": {"$set": {"items.$[].r": 1}}})
    assert "$ (first match positional)" in exposure.signature("update", {"u": {"$set": {"items.$.r": 1}}})


def test_profiler_entry_and_probe_command_normalise_to_the_same_statement():
    recorded = exposure.statements_of_entry(REFUND)
    sent = exposure._statements_of_command({"update": "orders", "updates": [{k: v for k, v in REFUND["command"].items() if k != "lsid"}]})
    assert [exposure.signature(*item) for item in recorded] == [exposure.signature(*item) for item in sent]
    assert exposure.statements_of_entry(INSERT) == [("insert", {})]
    assert "$db" not in exposure.signature(*exposure.statements_of_entry(READ)[0])


def test_probe_using_a_form_the_app_never_sends_is_not_sent(app):
    result = exposure.probe_exposure(_probe("F3.two", SEED, ONE_ID, TWO_IDS, READ_BACK), "read back", app)
    assert result == {"status": exposure.NOT_SENT, "step": "two identifiers", "kind": "update", "missing": ["$[<identifier>] x2 in one update"]}


def test_probe_using_only_forms_the_app_sends_is_sent(app):
    assert exposure.probe_exposure(_probe("F3.one", SEED, ONE_ID, READ_BACK), "read back", app)["status"] == exposure.SENT


def test_steps_after_the_divergence_are_not_judged(app):
    probe = _probe("F3.late", SEED, ONE_ID, READ_BACK, TWO_IDS)
    assert exposure.probe_exposure(probe, "read back", app)["status"] == exposure.SENT


def test_transactions_change_streams_and_ttl_are_never_judged(app):
    for op in ("txn_start", "watch_open", "wait_ttl"):
        probe = _probe("F4.t", SEED, {"op": op, "label": "multi-step"}, TWO_IDS, READ_BACK)
        assert exposure.probe_exposure(probe, "read back", app)["status"] == exposure.UNKNOWN


def test_a_command_kind_the_workload_never_recorded_is_unknown(app):
    index = _command("index", {"createIndexes": "c", "indexes": [{"key": {"e": 1}, "name": "e", "collation": {"locale": "en"}}]})
    assert exposure.probe_exposure(_probe("F6.i", index), "index", app)["status"] == exposure.UNKNOWN


def test_engine_only_needs_every_failing_probe_unsent_and_a_clean_replay(app):
    specs = {"F3.two": _probe("F3.two", SEED, TWO_IDS, READ_BACK), "F3.one": _probe("F3.one", SEED, ONE_ID, READ_BACK)}
    failing_two = [{"probe_id": "F3.two", "detail": {"at_step": "read back"}}]
    clean = {"replayed": 56, "equal": 56, "different": 0, "errors": 0}
    assert exposure.feature_exposure(failing_two, specs, clean, app)["engine_only"] is True
    assert exposure.feature_exposure(failing_two, specs, {**clean, "different": 1}, app)["engine_only"] is False
    assert exposure.feature_exposure(failing_two, specs, {"replayed": 0, "equal": 0, "different": 0, "errors": 0}, app)["engine_only"] is False
    both = failing_two + [{"probe_id": "F3.one", "detail": {"at_step": "read back"}}]
    assert exposure.feature_exposure(both, specs, clean, app)["engine_only"] is False
    assert exposure.feature_exposure([{"probe_id": "F3.missing", "detail": {}}], specs, clean, app)["engine_only"] is False


# ---------- the cost model ----------

PROBES = [
    _probe("F3.two", SEED, ONE_ID, TWO_IDS, READ_BACK),
    _probe("F4.abort", SEED, {"op": "txn_start", "label": "begin"}, {"op": "txn_abort", "label": "abort"}, READ_BACK),
    _probe("F8.invalid", SEED, READ_BACK),
]


def _runs():
    diff = {"verdict": "result_diff", "detail": {"silent": True, "at_step": "read back"}}
    results = [{"probe_id": probe["probe_id"], "feature_id": probe["feature_id"], **diff} for probe in PROBES]
    clean = {"replayed": 56, "equal": 56, "different": 0, "errors": 0}
    none = {"replayed": 0, "equal": 0, "different": 0, "errors": 0}
    features = {
        "F3": {"verdict": "result_diff", "replay": clean, "schema_rejections": []},
        "F4": {"verdict": "result_diff", "replay": none, "schema_rejections": []},
        "F8": {"verdict": "result_diff", "replay": clean, "schema_rejections": []},
    }
    return {"features": features, "probes": results, "replay": {"reads": {"shapes": []}}}


LEDGER = {"items": [{"id": f, "feature": f"feature {f}", "confidence": 0.97, "sources": []} for f in ("F3", "F4", "F8")]}


def test_engine_only_gap_is_listed_but_not_blocking_and_real_gaps_still_block():
    gaps = {gap["feature"]: gap for gap in tco.observed_gaps(_runs(), LEDGER, tco.load_assumptions(), PROBES, WORKLOAD)}
    assert gaps["F3"]["engine_only"] is True and gaps["F3"]["blocking"] is False
    assert gaps["F3"]["app_exposure"]["probes"]["F3.two"]["missing"] == ["$[<identifier>] x2 in one update"]
    assert gaps["F4"]["blocking"] is True and gaps["F4"]["engine_only"] is False  # a transaction probe is never cleared
    assert gaps["F8"]["blocking"] is True and gaps["F8"]["engine_only"] is False  # the app sends inserts and finds


def test_without_probe_definitions_every_difference_still_blocks():
    gaps = tco.observed_gaps(_runs(), LEDGER, tco.load_assumptions())
    assert all(gap["blocking"] for gap in gaps) and not any("engine_only" in gap for gap in gaps)


def test_engine_only_gap_carries_no_rewrite_or_incident_cost(tmp_path, monkeypatch):
    monkeypatch.setattr(tco, "OUT_DIR", tmp_path)
    monkeypatch.setattr(tco.meta_client, "is_configured", lambda: False)
    monkeypatch.setattr(subq_client, "ask_probabilities", lambda **k: {"available": False, "reason": "test"})
    (tmp_path / "t").mkdir()
    hours = {"hours_low": 10, "hours_base": 20, "hours_high": 40, "approach": "x"}
    (tmp_path / "t" / "rewrite_estimates.json").write_text(json.dumps({f"FerretDB|behavior:{f}": hours for f in ("F3", "F4", "F8")}))

    with_check = tco.run("t", _runs(), LEDGER, {}, probe_specs=PROBES, workload=WORKLOAD)["targets"]["FerretDB"]
    without = tco.run("t", _runs(), LEDGER, {})["targets"]["FerretDB"]
    rate = tco.load_assumptions()["people"]["engineer_cost_per_hour"]
    silent_risk = tco.load_assumptions()["risk"]["residual_incident_probability"]["silent"] * tco.load_assumptions()["risk"]["incident_cost"]["base"]
    assert with_check["economics"]["breakdown"]["base"]["rewrite_hours"] == without["economics"]["breakdown"]["base"]["rewrite_hours"] - 20
    assert with_check["economics"]["net"]["base"] == pytest.approx(without["economics"]["net"]["base"] + 20 * rate + silent_risk)
    f3 = next(gap for gap in with_check["gaps"] if gap["feature"] == "F3")
    assert f3["estimate"] is None and f3["blocking"] is False
    assert all(gap["estimate"] for gap in with_check["gaps"] if gap["blocking"])


# ---------- how the memo shows it ----------

def _engine_only_gap():
    gaps = tco.observed_gaps(_runs(), LEDGER, tco.load_assumptions(), PROBES, WORKLOAD)
    return {gap["feature"]: gap for gap in gaps if gap.get("engine_only")}


def test_memo_presents_an_engine_only_finding_as_not_blocking():
    from archaeologist import memo

    engine_only = _engine_only_gap()
    assert list(engine_only) == ["F3"]
    (line,) = memo._engine_only_lines(engine_only, "ShopLog")
    assert line.startswith("- **F3 (feature F3) is an engine-level finding ShopLog does not trigger.**")
    assert "`$[<identifier>] x2 in one update`" in line and "56 recorded F3 operations replayed equal" in line
    two_probes = {"F3": {**engine_only["F3"], "app_exposure": {"probes": {
        "a": {"missing": ["$[<identifier>] x2 in one update", "$lt"]}, "b": {"missing": ["$[<identifier>] x2 in one update"]}}}}}
    (shared,) = memo._engine_only_lines(two_probes, "ShopLog")
    assert "(it uses `$[<identifier>] x2 in one update`)" in shared  # only what every failing probe has in common
    assert "not counted as a blocking gap, and no rewrite is charged" in line
    runs = _runs()
    runs["features"]["F3"]["probes"] = [{"verdict": "result_diff"}]
    assert "Engine-level: this app never sends the form that differs" in memo._ferretdb_cell("F3", runs, None, set(engine_only))
    assert "Engine-level" not in memo._ferretdb_cell("F3", runs, None, set())
    findings = memo._probe_findings(runs, engine_only)
    assert any("F3.two" in line and "never sends the command at step `two identifiers`" in line for line in findings)
    assert not any("F4.abort" in line and "Engine-level" in line for line in findings)


def test_a_carried_subq_answer_is_labelled_wherever_it_is_printed():
    from archaeologist import brief

    subq = {"available": True, "model": "m", "probabilities": {"FerretDB": 0.0001},
            "carried_from": {"label": "answer from run R, not re-asked", "detail": "Asked in run R."}}
    assert brief.carried_note(subq) == " (answer from run R, not re-asked)"
    assert brief.carried_note({"available": True}) == "" and brief.carried_note(None) == ""
    info = {"evidence": "OBSERVED"}
    assert brief.confidence_label("FerretDB", info, None, subq).endswith("SubQ P(net-positive) <0.001 (answer from run R, not re-asked))")
