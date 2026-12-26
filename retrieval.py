"""Select a bounded set of page excerpts relevant to the research topic."""

import math
import re
from collections import Counter


MAX_PASSAGES = 8
MAX_PASSAGES_PER_PAGE = 2
MAX_PASSAGE_CHARS = 1_000
PASSAGE_OVERLAP = 150
_STOP_WORDS = frozenset("a an and are as at be by for from how in is it of on or that the to was what when where which who why with".split())


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", text.casefold())) - _STOP_WORDS


def _passages(text: str):
    text = " ".join(text.split())
    start = 0
    while start < len(text):
        end = min(start + MAX_PASSAGE_CHARS, len(text))
        if end < len(text):
            boundary = text.rfind(" ", end - PASSAGE_OVERLAP, end)
            if boundary != -1:
                end = boundary
        yield text[start:end].strip()
        if end == len(text):
            break
        start = end - PASSAGE_OVERLAP
        boundary = text.find(" ", start, end)
        if boundary != -1:
            start = boundary + 1


def retrieve_passages(topic: str, pages: list[dict]) -> list[dict]:
    """Rank excerpts by topic terms, with more weight for rarer matches."""
    query = _terms(topic)
    candidates = []
    frequencies = Counter()
    first_by_url = {}
    seen = set()
    for page in pages:
        url = page["url"]
        if not url:
            continue
        for text in _passages(page["text"]):
            identity = (url, text)
            if identity in seen:
                continue
            seen.add(identity)
            passage = {"url": url, "text": text}
            first_by_url.setdefault(url, passage)
            matches = query & _terms(text)
            frequencies.update(matches)
            candidates.append((passage, matches))

    weights = {
        term: 1 + math.log((1 + len(candidates)) / (1 + count))
        for term, count in frequencies.items()
    }
    ranked = sorted(
        ((passage, matches) for passage, matches in candidates if matches),
        key=lambda item: sum(weights[term] for term in sorted(item[1])),
        reverse=True,
    )
    if not ranked:
        return list(first_by_url.values())[:MAX_PASSAGES]

    selected = []
    counts = Counter()
    for passage, _ in ranked:
        url = passage["url"]
        if counts[url] >= MAX_PASSAGES_PER_PAGE:
            continue
        selected.append(passage)
        counts[url] += 1
        if len(selected) == MAX_PASSAGES:
            break
    return selected
