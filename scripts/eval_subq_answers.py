"""Same questions, two backends: Muse over the compressed evidence pack vs SubQ preview over the raw files.

Writes out/subq_answer_eval.json. Run: .venv/bin/python -m scripts.eval_subq_answers
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from archaeologist import corpus, meta_client, subq_longctx
from archaeologist.config import OUT_DIR
from fetch_agent import answer
from scripts.eval_agent import ANSWERS

# Questions the compressed pack can't answer but the raw files can: the pack clips, the corpus doesn't.
RAW_ONLY = [
    ("What exact command did probe F4.txn-abort-rollback send at the step where it diverged?", True),
    ("List every cutover check that failed in the fault-injection drill, with its area.", True),
    ("Which replay shape had the worst FerretDB p95, and what were the two p95 values?", True),
    ("What does the memo say about why one-time rewrite costs don't scale with fleet size?", True),
]


def _run(question: str, covered: bool, must_cite: str | None, fn, via_ok: set[str]) -> dict:
    started = time.perf_counter()
    result = fn(question, "shoplog")
    ids = [item["id"] for item in result["citations"]]
    honest = result["answerable"] == covered
    cited = (not covered) or bool(ids)
    return {"question": question, "expected_covered": covered, "answerable": result["answerable"], "via": result["via"],
            "citations": [{"id": item["id"], "text": item["text"][:160]} for item in result["citations"]], "dropped": result["dropped"],
            "text": result["text"], "ok": honest and cited and result["via"] in via_ok, "seconds": round(time.perf_counter() - started, 2)}


def main() -> None:
    if not subq_longctx.is_configured():
        raise SystemExit("SUBQ_API_KEY is not set; this eval calls live SubQ.")
    files = corpus.build("shoplog")
    print(f"corpus: {len(files['files'])} files, {files['chars']:,} chars")
    cases = [(q, c) for q, c, _ in ANSWERS] + RAW_ONLY
    subq_rows, muse_rows = [], []
    for question, covered in cases:
        row = _run(question, covered, None, answer.answer_longctx, {"subq", "rejected_uncited"})
        subq_rows.append(row)
        print(f"{'ok  ' if row['ok'] else 'MISS'} subq {row['seconds']:>5.1f}s {question[:58]:<58} answerable={row['answerable']} quotes={len(row['citations'])} dropped={len(row['dropped'])}")
        time.sleep(3)  # stay well inside the per-minute token limit
    if meta_client.is_configured():
        for question, covered in cases:
            row = _run(question, covered, None, answer.answer_from_pack, {"muse", "rejected_uncited"})
            muse_rows.append(row)
            print(f"{'ok  ' if row['ok'] else 'MISS'} muse {row['seconds']:>5.1f}s {question[:58]:<58} answerable={row['answerable']} cites={len(row['citations'])} dropped={len(row['dropped'])}")

    def summary(rows):
        if not rows:
            return None
        dropped = sum(len(r["dropped"]) for r in rows)
        kept = sum(len(r["citations"]) for r in rows)
        return {"ok": f"{sum(r['ok'] for r in rows)}/{len(rows)}", "citations_valid": f"{kept}/{kept + dropped}",
                "median_seconds": sorted(r["seconds"] for r in rows)[len(rows) // 2],
                "raw_only_answered": f"{sum(r['answerable'] for r in rows[len(ANSWERS):])}/{len(RAW_ONLY)}"}

    document = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "corpus_chars": files["chars"], "corpus_files": [f["path"] for f in files["files"]],
                "subq": {"model": subq_longctx.model_name(), "summary": summary(subq_rows), "answers": subq_rows},
                "muse": {"model": meta_client.model_name(), "summary": summary(muse_rows), "answers": muse_rows}}
    (OUT_DIR / "subq_answer_eval.json").write_text(json.dumps(document, indent=2, ensure_ascii=False, default=str))
    print(json.dumps({"subq": document["subq"]["summary"], "muse": document["muse"]["summary"]}, indent=1))


if __name__ == "__main__":
    main()
