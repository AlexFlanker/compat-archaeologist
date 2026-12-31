"""The raw files of one assessment, uncompressed, for a long-context model to answer from.

Unlike evidence_pack, nothing is summarized or clipped: every file in out/<profile>/, the probe
definitions and the assumptions go in as they are. docs/RULES.md (the answer key for the hidden
business rules) is never included, so the same blind promise the extractors make holds here.
A citation is a verbatim quote from a named file, and check_quotes verifies it against that file.
"""

from __future__ import annotations

import re

from archaeologist.config import OUT_DIR, PROBES_DIR, ROOT

MAX_CHARS = 12_000_000  # about 3M tokens, the largest request the SubQ key accepts in one minute
EXCLUDED_NAMES = {"RULES.md"}
ELLIPSIS = re.compile(r"\.\.\.|…|\[\.\.\.\]|\[…\]")
WHITESPACE = re.compile(r"\s+")
UNICODE_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")


def _squash(text: str) -> str:
    """Whitespace removed and JSON \\uXXXX escapes decoded, so a quote copied from a rendered value still matches the file."""
    text = UNICODE_ESCAPE.sub(lambda match: chr(int(match.group(1), 16)), text)
    return WHITESPACE.sub("", text)


def build(profile: str) -> dict:
    files: list[dict] = []
    folder = OUT_DIR / profile
    candidates = sorted(folder.iterdir()) if folder.exists() else []
    candidates += [PROBES_DIR / f"{profile}.json", ROOT / "assumptions.yaml"]
    for path in candidates:
        if not path.is_file() or path.name in EXCLUDED_NAMES or path.suffix not in {".json", ".md", ".yaml", ".yml", ".txt"}:
            continue
        files.append({"path": str(path.relative_to(ROOT)), "text": path.read_text()})
    total = 0
    kept = []
    for item in files:
        if total + len(item["text"]) > MAX_CHARS:
            break
        kept.append(item)
        total += len(item["text"])
    return {"profile": profile, "files": kept, "chars": total}


def render(corpus: dict) -> str:
    return "\n".join(f'<file path="{item["path"]}">\n{item["text"]}\n</file>' for item in corpus["files"])


def check_quotes(corpus: dict, quotes: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keeps quotes whose every span (split on ellipses) appears, whitespace aside, in the named file."""
    squashed = {item["path"]: _squash(item["text"]) for item in corpus["files"]}
    kept, dropped, seen = [], [], set()
    for quote in quotes or []:
        path = str(quote.get("file", "")).strip()
        text = str(quote.get("quote", ""))
        spans = [_squash(span) for span in ELLIPSIS.split(text)]
        spans = [span for span in spans if span]
        haystack = squashed.get(path)
        if haystack is None or not spans or not all(span in haystack for span in spans):
            dropped.append({"file": path, "quote": text})
            continue
        key = (path, "".join(spans))
        if key not in seen:
            seen.add(key)
            kept.append({"file": path, "quote": text.strip()})
    return kept, dropped
