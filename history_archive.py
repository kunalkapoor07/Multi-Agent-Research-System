"""Portable, user-owned completed-report archives (not server-side storage)."""

import json

VERSION = 1
MAX_REPORTS = 10
MAX_ARCHIVE_BYTES = 4 * 1024 * 1024
_FIELDS = {"topic", "finished", "report"}


def _validate(reports):
    if not isinstance(reports, list) or len(reports) > MAX_REPORTS:
        raise ValueError("An archive must contain a list of up to ten reports.")
    for item in reports:
        if not isinstance(item, dict) or set(item) != _FIELDS or any(not isinstance(value, str) for value in item.values()):
            raise ValueError("Invalid archived report fields.")
        if not item["topic"].strip() or len(item["topic"]) > 300 or not item["finished"].strip() or len(item["finished"]) > 64:
            raise ValueError("Invalid archived report title or date.")
        if not item["report"].strip() or len(item["report"]) > MAX_ARCHIVE_BYTES:
            raise ValueError("Invalid archived report text.")
    return reports


def export_history(reports: list[dict]) -> bytes:
    document = {"version": VERSION, "reports": _validate(reports)}
    data = json.dumps(document, ensure_ascii=False).encode("utf-8")
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive is too large; download individual reports instead.")
    return data


def import_history(data: bytes) -> list[dict]:
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive exceeds the 4 MiB limit.")
    try:
        document = json.loads(data)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError("Archive is not valid JSON.") from error
    if (not isinstance(document, dict) or set(document) != {"version", "reports"}
            or type(document["version"]) is not int or document["version"] != VERSION):
        raise ValueError("Unsupported report archive format.")
    return _validate(document["reports"])


def merge_history(current: list[dict], imported: list[dict]) -> list[dict]:
    """Preserve current-session reports first and add distinct archived reports."""
    merged = []
    seen = set()
    for report in _validate(current) + _validate(imported):
        identity = tuple(report[key] for key in sorted(_FIELDS))
        if identity not in seen:
            merged.append(report.copy())
            seen.add(identity)
        if len(merged) == MAX_REPORTS:
            break
    return merged
