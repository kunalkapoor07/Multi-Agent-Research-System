"""Opt-in local JSON checkpoints for CLI research runs."""

import json
import os
import tempfile
from pathlib import Path

VERSION = 1
MAX_CHECKPOINT_BYTES = 8 * 1024 * 1024
TEXT_FIELDS = ("search", "search_results", "reader", "draft", "critic", "report")


def _validate_state(state):
    if not isinstance(state, dict) or state.keys() - {*TEXT_FIELDS, "plan", "completed_searches", "pages"}:
        raise ValueError("Invalid checkpoint state.")
    for key in TEXT_FIELDS:
        if key in state and not isinstance(state[key], str):
            raise ValueError(f"Invalid checkpoint field: {key}.")
    if "plan" in state and (not isinstance(state["plan"], list) or not 1 <= len(state["plan"]) <= 3
                            or any(not isinstance(q, str) or not q or len(q) > 400 for q in state["plan"])):
        raise ValueError("Invalid checkpoint search plan.")
    if "completed_searches" in state and (not isinstance(state["completed_searches"], dict)
            or any(key not in state.get("plan", []) or not isinstance(value, str)
                   for key, value in state["completed_searches"].items())):
        raise ValueError("Invalid checkpoint search results.")
    if "pages" in state and (not isinstance(state["pages"], list)
            or any(not isinstance(page, dict) or set(page) != {"url", "text"}
                   or any(not isinstance(value, str) for value in page.values()) for page in state["pages"])):
        raise ValueError("Invalid checkpoint pages.")
    for key, required in {
        "search": ("plan", "search_results"), "reader": ("search", "pages"),
        "draft": ("reader",), "critic": ("draft",), "report": ("critic",),
    }.items():
        if key in state and not all(dependency in state for dependency in required):
            raise ValueError(f"Incomplete checkpoint stage: {key}.")
    return state


def load_checkpoint(path: Path, topic: str) -> dict:
    """Load JSON for exactly this topic; never deserialize executable objects."""
    with path.open("rb") as stream:
        data = stream.read(MAX_CHECKPOINT_BYTES + 1)
    if len(data) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Checkpoint exceeds the supported size.")
    try:
        document = json.loads(data)
    except (ValueError, UnicodeError) as error:
        raise ValueError("Checkpoint is not valid JSON.") from error
    if not isinstance(document, dict) or document.get("version") != VERSION:
        raise ValueError("Unsupported checkpoint version.")
    if document.get("topic") != topic:
        raise ValueError("Checkpoint belongs to a different research topic.")
    return _validate_state(document.get("state"))


def save_checkpoint(path: Path, topic: str, state: dict) -> None:
    """Atomically replace a checkpoint using a private temporary file."""
    _validate_state(state)
    data = json.dumps({"version": VERSION, "topic": topic, "state": state}, ensure_ascii=False).encode("utf-8")
    if len(data) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Checkpoint exceeds the supported size.")
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
