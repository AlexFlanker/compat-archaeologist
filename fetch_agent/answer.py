"""Answers a free question from the evidence pack only. Every citation is checked; an uncited answer is never sent."""

from __future__ import annotations

import json

from archaeologist import corpus, evidence_pack, meta_client, subq_longctx
from archaeologist.config import env

ANSWER_TIMEOUT_S = 60
LONGCTX_TIMEOUT_S = 180

ANSWER_PROMPT = """You answer questions about one migration assessment produced by Compat Archaeologist.
You may use ONLY the facts below. Each fact starts with its id in brackets.

Rules:
- Every claim must come from a fact; put the ids you used in "citations" (ids only, without brackets).
- If the facts don't cover the question, set "answerable" to false and say briefly what the assessment does cover. Never guess numbers.
- Values labeled inferred or Muse estimates are estimates; say so when you use them.
- Answer in the language of the question. Be concise: at most 120 words, plain text, no markdown tables.
- The engine names are MongoDB (source), FerretDB (observed by probes and replay) and AWS DocumentDB (inferred from documentation only).

FACTS
"""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "answerable": {"type": "boolean"},
    },
    "required": ["answer", "citations", "answerable"],
    "additionalProperties": False,
}

LONGCTX_PROMPT = """You answer questions about one migration assessment produced by Compat Archaeologist.
Below are the assessment's raw output files, each inside <file path="..."> tags. Use ONLY these files.

Rules:
- Every claim must be backed by a verbatim quote from one of the files: put them in "quotes" as {"file": the path exactly as in the tag, "quote": a short contiguous passage copied character for character}. Prefer several short quotes (under 300 characters each) to one long one. Never paraphrase inside a quote and never join distant passages with an ellipsis.
- "answer" is plain prose for a person. Never put JSON, file paths or the quote objects inside it; the quotes are shown separately.
- If the files don't cover the question, set "answerable" to false and say briefly what the assessment does cover. Never guess numbers.
- Values labeled inferred or Muse estimates are estimates; say so when you use them.
- Answer in the language of the question. Be concise: at most 120 words, plain text, no markdown tables.
- The engine names are MongoDB (source), FerretDB (observed by probes and replay) and AWS DocumentDB (inferred from documentation only).

FILES
"""

LONGCTX_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "quotes": {"type": "array", "items": {"type": "object", "properties": {"file": {"type": "string"}, "quote": {"type": "string"}},
                                              "required": ["file", "quote"], "additionalProperties": False}},
        "answerable": {"type": "boolean"},
    },
    "required": ["answer", "quotes", "answerable"],
    "additionalProperties": False,
}

NOT_COVERED = ("The evidence from this assessment doesn't cover that, so I won't guess. I can answer questions about the verdict, "
               "each gap (F1 to F11), the probes, the cost model and its assumptions, the cutover rehearsal and the hidden business rules.")


def backend() -> str:
    """"muse" answers from the compressed evidence pack; "subq" answers from the raw files with SubQ's long-context model."""
    return (env("ANSWER_BACKEND", "muse") or "muse").lower()


def answer(question: str, profile: str, history: list[dict] | None = None, focus: str | None = None) -> dict:
    """Returns {text, citations, answerable, dropped, via}. With ANSWER_BACKEND=subq, falls back to Muse when SubQ is down."""
    if backend() == "subq":
        try:
            return answer_longctx(question, profile, history, focus)
        except subq_longctx.SubQUnavailable as exc:
            print(f"  [answer] SubQ unavailable ({exc}); falling back to Muse", flush=True)
            return {**answer_from_pack(question, profile, history, focus), "fallback_from": "subq"}
    return answer_from_pack(question, profile, history, focus)


def answer_longctx(question: str, profile: str, history: list[dict] | None = None, focus: str | None = None) -> dict:
    """The whole out/<profile>/ in one prompt; every quote is checked against the file it names. Raises SubQUnavailable."""
    files = corpus.build(profile)
    user = {"question": question, "earlier_turns": history or [], "gap_in_view": focus}
    result = subq_longctx.structured(
        purpose="agent_answer_longctx", system=LONGCTX_PROMPT + corpus.render(files),
        user=json.dumps(user, ensure_ascii=False), schema=LONGCTX_SCHEMA, schema_name="answer", max_tokens=4000, timeout_s=LONGCTX_TIMEOUT_S,
    )
    kept, dropped = corpus.check_quotes(files, result.get("quotes") or [])
    if result.get("answerable") and not kept:
        return {"text": NOT_COVERED, "citations": [], "answerable": False, "dropped": dropped, "via": "rejected_uncited"}
    return {"text": str(result.get("answer", "")).strip(), "citations": [{"id": f"quote:{item['file']}", "text": item["quote"]} for item in kept],
            "answerable": bool(result.get("answerable")), "dropped": dropped, "via": "subq"}


def answer_from_pack(question: str, profile: str, history: list[dict] | None = None, focus: str | None = None) -> dict:
    pack = evidence_pack.build(profile)
    user = {"question": question, "earlier_turns": history or [], "gap_in_view": focus}
    try:
        result = meta_client.structured(
            purpose="agent_answer", system=ANSWER_PROMPT + evidence_pack.render(pack),
            user=json.dumps(user, ensure_ascii=False), schema=ANSWER_SCHEMA, schema_name="answer",
            max_tokens=4000, timeout_s=ANSWER_TIMEOUT_S, attempts=2,
        )
    except meta_client.MetaUnavailable as exc:
        return {"text": f"I can't reach the language model right now ({exc}), so I can only show the cards. Try \"what breaks\" or \"show the reversal\".",
                "citations": [], "answerable": False, "dropped": [], "via": "unavailable"}
    kept, dropped = evidence_pack.check_citations(pack, result.get("citations") or [])
    if result.get("answerable") and not kept:
        return {"text": NOT_COVERED, "citations": [], "answerable": False, "dropped": dropped, "via": "rejected_uncited"}
    facts = {fact["id"]: fact["text"] for fact in pack["facts"]}
    return {"text": result["answer"].strip(), "citations": [{"id": item, "text": facts[item]} for item in kept],
            "answerable": bool(result.get("answerable")), "dropped": dropped, "via": "muse"}
