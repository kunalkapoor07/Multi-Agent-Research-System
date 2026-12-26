"""Bounded, deterministic lexical + character-trigram passage retrieval."""

import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache


MAX_PASSAGES = 8
MAX_PASSAGES_PER_PAGE = 2
MAX_PASSAGE_CHARS = 1_000
PASSAGE_OVERLAP = 150
MAX_QUERY_TERMS = 64
FUZZY_MIN_SIMILARITY = 0.56
_STOP_WORDS = frozenset("a an and are as at be by for from how in is it of on or that the to was what when where which who why with".split())


def _tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return [word for word in re.findall(r"[^\W_]+", normalized) if word not in _STOP_WORDS]


def _trigrams(word: str) -> frozenset[str]:
    padded = f"^{word}$"
    return frozenset(padded[i:i + 3] for i in range(len(padded) - 2))


def _similarity(query: str, word: str, grams) -> float:
    # Only lexical spelling/inflection matches; never fuzzily match quantities,
    # IDs or short acronyms. This is not semantic entailment.
    if not query.isalpha() or not word.isalpha() or min(len(query), len(word)) < 5:
        return 0.0
    if query[0] != word[0] or abs(len(query) - len(word)) > max(2, len(query) // 4):
        return 0.0
    left, right = grams(query), grams(word)
    return 2 * len(left & right) / (len(left) + len(right))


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
    """Combine BM25-style exact matches, cautious character matches and phrase coverage."""
    query_tokens = _tokens(topic)[:MAX_QUERY_TERMS]
    query = set(query_tokens)
    query_pairs = set(zip(query_tokens, query_tokens[1:]))
    # The cache is intentionally per retrieval call. Research tokens never linger
    # in a shared cross-session cache on a hosted workspace.
    grams = lru_cache(maxsize=4096)(_trigrams)
    candidates = []
    first_by_url = {}
    frequencies = Counter()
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
            words = _tokens(text)
            counts = Counter(words)
            exact = query & counts.keys()
            fuzzy = {}
            for term in sorted(query - exact):
                similarity = max((_similarity(term, word, grams) for word in counts), default=0.0)
                if similarity >= FUZZY_MIN_SIMILARITY:
                    fuzzy[term] = similarity
            frequencies.update(exact | fuzzy.keys())
            pairs = set(zip(words, words[1:]))
            candidates.append((passage, counts, exact, fuzzy, len(query_pairs & pairs)))

    weights = {
        term: 1 + math.log((1 + len(candidates)) / (1 + count))
        for term, count in frequencies.items()
    }
    average_length = sum(sum(counts.values()) for _, counts, *_ in candidates) / max(1, len(candidates))

    def score(item):
        _, counts, exact, fuzzy, phrase_matches = item
        # Saturate repeated terms and normalize for passage length, preventing
        # long boilerplate-heavy passages from winning purely on term counts.
        normalizer = 1.2 * (0.25 + 0.75 * sum(counts.values()) / max(average_length, 1))
        lexical = sum(weights[term] * (2.2 * counts[term]) / (counts[term] + normalizer)
                      for term in sorted(exact))
        approximate = sum(0.45 * weights[term] * fuzzy[term] for term in sorted(fuzzy))
        return lexical + approximate + 0.6 * phrase_matches

    ranked = sorted(
        (item for item in candidates if item[2] or item[3]),
        key=score,
        reverse=True,
    )
    if not ranked:
        return list(first_by_url.values())[:MAX_PASSAGES]

    selected = []
    counts = Counter()
    for passage, *_ in ranked:
        url = passage["url"]
        if counts[url] >= MAX_PASSAGES_PER_PAGE:
            continue
        selected.append(passage)
        counts[url] += 1
        if len(selected) == MAX_PASSAGES:
            break
    return selected
