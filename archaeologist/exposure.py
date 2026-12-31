"""Does the application itself send the command a probe diverged on?

A probe can exercise a form of a feature that the application never uses, for example two arrayFilters
identifiers in one update when the application only ever uses one. The difference is real for the engine,
but it says nothing about this application. This module compares the structure of each probe command
with every command in the recorded workload: the command name, the operators and stages it uses,
positional update forms (with the number of distinct filtered identifiers) and a few options. Values,
field names and collection names are ignored.

A probe step "is sent by the app" when some recorded command of the same kind uses everything the step
uses. Transactions, change streams and TTL waits are behaviour across several commands, which the query
log cannot match one command at a time, so a probe that uses them is never judged here.
"""

from __future__ import annotations

import re

from bson import json_util

from archaeologist.extract_querylog import clean_command, operators_in

MULTI_STEP_OPS = {"txn_start", "txn_commit", "txn_abort", "watch_open", "watch_next", "watch_close", "wait_ttl"}
OPTION_KEYS = ("arrayFilters", "collation", "hint", "let")
FILTERED_IDENTIFIER = re.compile(r"\$\[([^\]]+)\]")
PLAIN_POSITIONAL = re.compile(r"(^|\.)\$($|\.)")

SENT = "sent_by_app"
NOT_SENT = "not_sent_by_app"
UNKNOWN = "unknown"


def _statements_of_command(command: dict) -> list[tuple[str, dict]]:
    """(kind, body) for each statement of a database command, as a probe sends it."""
    if not command:
        return []
    name = next(iter(command))
    if name == "update":
        return [("update", statement) for statement in command.get("updates") or [] if isinstance(statement, dict)]
    if name == "delete":
        return [("delete", statement) for statement in command.get("deletes") or [] if isinstance(statement, dict)]
    if name.lower() == "findandmodify":
        return [("findAndModify", command)]
    if name == "insert":
        return [("insert", {})]  # The documents are data, not structure.
    return [(name, command)]


def statements_of_entry(entry: dict) -> list[tuple[str, dict]]:
    """(kind, body) for one profiler entry. The profiler logs each update and delete statement on its own."""
    op = entry.get("op")
    if op == "update":
        return [("update", clean_command(entry))]
    if op == "remove":
        return [("delete", clean_command(entry))]
    if op == "insert":
        return [("insert", {})]
    return _statements_of_command(clean_command(entry))


def _update_paths(kind: str, body: dict) -> list[str]:
    update = body.get("u") if kind == "update" else body.get("update") if kind == "findAndModify" else None
    if not isinstance(update, dict):
        return []
    return [path for operator, fields in update.items() if operator.startswith("$") and isinstance(fields, dict) for path in fields]


def signature(kind: str, body: dict) -> frozenset[str]:
    """The structure of one statement: kind, operators and stages, positional forms and options."""
    tokens = {kind}
    if kind == "insert":
        return frozenset(tokens)
    tokens.update(operators_in(body))
    paths = _update_paths(kind, body)
    identifiers = {name for path in paths for name in FILTERED_IDENTIFIER.findall(path) if name}
    if identifiers:
        tokens.add(f"$[<identifier>] x{len(identifiers)} in one update")
    if any("$[]" in path for path in paths):
        tokens.add("$[] (all positional)")
    if any(PLAIN_POSITIONAL.search(path) for path in paths):
        tokens.add("$ (first match positional)")
    tokens.update(key for key in OPTION_KEYS if key in body)
    if body.get("upsert") is True:
        tokens.add("upsert")
    if body.get("multi") is True:
        tokens.add("multi")
    return frozenset(tokens)


def app_signatures(entries: list[dict]) -> dict[str, list[frozenset[str]]]:
    """Every distinct statement structure in the recorded workload, by kind."""
    found: dict[str, set[frozenset[str]]] = {}
    for entry in entries:
        for kind, body in statements_of_entry(entry):
            found.setdefault(kind, set()).add(signature(kind, body))
    return {kind: sorted(shapes, key=sorted) for kind, shapes in found.items()}


def _labels(steps: list[dict]) -> list[str]:
    # Same default as probe_runner.run_probe, so at_step labels line up.
    return [step.get("label") or f"step{index + 1}" for index, step in enumerate(steps)]


def probe_exposure(probe: dict, at_step: str | None, app: dict[str, list[frozenset[str]]]) -> dict:
    """Whether the recorded workload sends every command the probe ran up to the step that diverged."""
    steps = probe.get("steps") or []
    labels = _labels(steps)
    end = labels.index(at_step) + 1 if at_step in labels else len(steps)
    judged = steps[:end]
    if any(step.get("op") in MULTI_STEP_OPS for step in judged):
        return {"status": UNKNOWN, "reason": "uses transactions, change streams or TTL waits, which the query log cannot match one command at a time"}
    compared = 0
    for label, step in zip(labels, judged):
        if step.get("op") != "command":
            continue
        try:
            command = json_util.loads(step.get("command_ejson") or "{}")
        except ValueError:
            return {"status": UNKNOWN, "reason": f"step '{label}' could not be parsed"}
        for kind, body in _statements_of_command(command):
            recorded = app.get(kind)
            if not recorded:
                continue  # The app sends no command of this kind that the profiler saw, so there is nothing to compare.
            shape = signature(kind, body)
            compared += 1
            if not any(shape <= other for other in recorded):
                closest = min(recorded, key=lambda other: (len(shape - other), len(other - shape)))
                return {"status": NOT_SENT, "step": label, "kind": kind, "missing": sorted(shape - closest)}
    if not compared:
        return {"status": UNKNOWN, "reason": "no command in the probe has a recorded counterpart of the same kind"}
    return {"status": SENT}


def feature_exposure(failing: list[dict], specs: dict[str, dict], replay: dict, app: dict[str, list[frozenset[str]]]) -> dict:
    """A feature's difference is engine-only when every failing probe diverged on a command the app never sends,
    and the app's own recorded operations for the feature replayed on the target with no difference and no error."""
    probes = {
        result["probe_id"]: probe_exposure(specs[result["probe_id"]], (result.get("detail") or {}).get("at_step"), app)
        if result["probe_id"] in specs
        else {"status": UNKNOWN, "reason": "probe definition not available"}
        for result in failing
    }
    replay_clean = replay.get("replayed", 0) > 0 and not replay.get("different") and not replay.get("errors")
    engine_only = bool(probes) and replay_clean and all(entry["status"] == NOT_SENT for entry in probes.values())
    return {"engine_only": engine_only, "replay": dict(replay), "probes": probes}
