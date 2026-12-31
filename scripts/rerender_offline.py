"""Recomputes the cost model and re-renders the memo from a run's committed files, with no database and no model call.

Use it when the code that turns evidence into a decision changes, but the evidence does not. Everything measured
(probes, replay, cutover, business questions, dataset size) stays as that run wrote it. SubQ is never asked:
its earlier answers are kept and labeled with the run they came from. Muse is never asked: a rewrite estimate
missing from out/<profile>/rewrite_estimates.json stays missing.

Run: .venv/bin/python scripts/rerender_offline.py --profile shoplog
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from archaeologist import docdb_inferred, memo, meta_client, probes, strategy, subq_client, tco, upgrade  # noqa: E402
from archaeologist.config import OUT_DIR  # noqa: E402
from archaeologist.extract_querylog import load_log, query_log_path  # noqa: E402

MEASURED_MB = re.compile(r"projected from the measured ([\d.]+) MB")


def _no_paid_calls() -> None:
    """Even with keys in .env, nothing here may reach a paid API."""
    meta_client.is_configured = lambda: False
    subq_client.ask_probabilities = lambda **kwargs: {"available": False, "reason": "not asked: offline re-render"}


def _json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def _blocking(doc: dict) -> dict[str, bool]:
    return {gap["key"]: gap["blocking"] for gap in doc["targets"][tco.FERRETDB]["gaps"]}


def _money(value: float) -> str:
    return f"{'-' if value < 0 else '+'}${abs(value):,.0f}"


def _carry_subq(old: dict, new: dict, run_id: str) -> list[str]:
    """Keeps the earlier SubQ answers, labeled. Returns the gaps whose blocking status changed since they were asked.

    What the answers were asked on is kept with them, so running this again on its own output says the same thing.
    """
    earlier = (old.get("subq") or {}).get("carried_from")
    if earlier:
        run_id, asked_blocking, asked_net = earlier["run_id"], set(earlier["blocking_when_asked"]), earlier["net_when_asked"]
    else:
        asked_blocking = {key for key, blocking in _blocking(old).items() if blocking}
        asked_net = old["targets"][tco.FERRETDB]["economics"]["net"]["base"]
    after = _blocking(new)
    changed = sorted(key.split(":", 1)[1] for key in asked_blocking if not after.get(key, False))
    asked = (
        f"given when {', '.join(changed)} still counted as blocking ({len(asked_blocking)} blocking gaps on FerretDB, 12-month net "
        f"{_money(asked_net)}); the cost model now shows {sum(after.values())} and {_money(new['targets'][tco.FERRETDB]['economics']['net']['base'])}"
        if changed
        else "given on the same blocking gaps as shown here"
    )
    carried = {
        "run_id": run_id,
        "label": f"run {run_id}'s answer, not re-asked",
        "detail": f"These SubQ answers are from run {run_id} and were not re-asked after the cost model changed: they were {asked}.",
        "blocking_when_asked": sorted(asked_blocking),
        "net_when_asked": asked_net,
    }
    if old.get("subq", {}).get("available"):
        new["subq"] = {**old["subq"], "carried_from": carried}
    old_walk = (old.get("reversal") or {}).get("subq") or {}
    if old_walk.get("with_evidence") is not None:
        # The paper-only question had the same facts then and now; the with-evidence answer is the one above.
        new["reversal"]["subq"] = {**old_walk, "carried_from": carried}
    return changed


def _mutation_is_from_run(mutation: dict | None, runs: dict, timing: dict | None) -> bool:
    """True when the planted-gap test ran inside the same pipeline run (after its probe run, before it finished)."""
    if not mutation or not timing:
        return False
    started = datetime.strptime(runs["run_id"][:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
    return started <= datetime.fromisoformat(mutation["at"]) <= datetime.fromisoformat(timing["finished_at"])


def rerender(profile: str, today: str) -> dict:
    _no_paid_calls()
    out = OUT_DIR / profile
    runs, ledger = _json(out / "runs.json"), _json(out / "ledger.json")
    old_tco_text = (out / "tco.json").read_text()
    old_tco = json.loads(old_tco_text)
    old_memo = (out / "memo.md").read_text()
    found = MEASURED_MB.search(old_memo)
    if not found:
        raise SystemExit(f"out/{profile}/memo.md does not state the measured dataset size; re-run the pipeline instead")
    measured_bytes = int(float(found.group(1)) * 1e6)

    feature_ids = [item["id"] for item in ledger["items"]]
    docdb, ferretdb_documented = docdb_inferred.assess(profile, feature_ids), docdb_inferred.assess_ferretdb(feature_ids)
    active, invalid = probes.load_cached(profile), probes.load_invalid(profile)
    workload = load_log(query_log_path(profile))
    result = tco.run(profile, runs, ledger, docdb, ferretdb_documented, probe_specs=active, workload=workload)
    changed = _carry_subq(old_tco, result, runs["run_id"])
    (out / "tco.json").write_text(json.dumps(result, indent=2, default=str))

    held_out = _json(out / "heldout.json")
    mutation = _json(out / "mutation_test.json")
    provenance = probes.provenance(active + invalid, held_out) if runs.get("probe_origin") == "muse" and held_out else None
    note = (
        f"Re-rendered offline on {today} from the committed files of run `{runs['run_id']}` (scripts/rerender_offline.py; no database, no model call). "
        "Probe, replay, cutover, business-question and dataset-size numbers are that run's. "
        "The cost model was recomputed with the rule that a difference blocks only when the app sends the command a probe diverged on"
        + (f", which takes {', '.join(changed)} off the blocking list" if changed else "")
        + ". SubQ answers were not re-asked; they are that run's."
    )
    memo.write(
        profile, ledger, runs, _json(out / "self_check.json"), docdb, result, invalid, ferretdb_documented, _json(out / "explain.json"),
        cutover=_json(out / "cutover_clean.json"), drill=_json(out / "cutover_drill.json"), measured_bytes=measured_bytes,
        upgrade=upgrade.load(profile), questions=_json(out / "business_questions.json"), scoreboard=_json(out / "scoreboard.json"),
        edge=_json(out / "edge_cases.json"), mutation=mutation, heldout=held_out,
        mutation_is_stale=not _mutation_is_from_run(mutation, runs, _json(out / "timing.json")), provenance=provenance,
        strategy_notes=strategy.roster().get("notes") if mutation else None, note=note,
    )
    return {"profile": profile, "changed": changed, "net_before": old_tco["targets"][tco.FERRETDB]["economics"]["net"],
            "net_after": result["targets"][tco.FERRETDB]["economics"]["net"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--profile", default="shoplog")
    parser.add_argument("--date", default=datetime.now(timezone.utc).date().isoformat(), help="Date printed in the memo note")
    arguments = parser.parse_args()
    print(json.dumps(rerender(arguments.profile, arguments.date), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
