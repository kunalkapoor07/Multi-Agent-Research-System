"""Check whether report links match pages retrieved during the run."""

from urllib.parse import urlsplit

from markdown_it import MarkdownIt
from retrieval import retrieve_passages


_markdown = MarkdownIt("commonmark")
MAX_CITATION_EXCERPTS = 6


def _url_key(url: str) -> tuple | None:
    try:
        parts = urlsplit(_markdown.normalizeLink(url))
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return None
        if parts.username is not None or parts.password is not None:
            return None
        default_port = 443 if parts.scheme == "https" else 80
        port = default_port if parts.port is None else parts.port
        return parts.scheme, parts.hostname, port, parts.path or "/", parts.query
    except ValueError:
        return None


def _link_contexts(report: str):
    for token in _markdown.parse(report):
        children = token.children or ()
        context = " ".join(child.content for child in children if child.type == "text")
        for child in children:
            if child.type == "link_open":
                url = child.attrGet("href")
                if url and url.lower().startswith(("http://", "https://")):
                    yield url, context


def _report_links(report: str):
    for url, _ in _link_contexts(report):
        yield url


def _as_code(url: str) -> str:
    # Some URLs contain backticks. Select a delimiter absent from the address.
    delimiter = "`"
    while delimiter in url:
        delimiter += "`"
    return f"{delimiter} {url} {delimiter}"


def append_citation_audit(report: str, pages: list[dict]) -> str:
    """Track each distinct citation context, while counting unique source URLs."""
    read = {}
    for page in pages:
        if (key := _url_key(page["url"])) is not None:
            read.setdefault(key, []).append(page)
    confirmed = 0
    unconfirmed = []
    excerpts = []
    seen = set()
    contexts = set()
    for url, context in _link_contexts(report):
        key = _url_key(url)
        identity = key if key is not None else url
        # A single paper can be cited for multiple different assertions. A URL
        # match alone must never imply that each assertion is supported.
        context_key = (identity, context)
        if context_key in contexts:
            continue
        contexts.add(context_key)
        first_seen = identity not in seen
        seen.add(identity)
        if key in read:
            confirmed += first_seen
            if len(excerpts) < MAX_CITATION_EXCERPTS:
                passages = retrieve_passages(context, read[key])
                if passages:
                    excerpts.append((url, context, passages[0]["text"]))
        elif first_seen:
            unconfirmed.append(url)

    lines = [
        "## Citation check",
        f"The reader retrieved text for {confirmed} of {len(seen)} unique HTTP(S) links in this report.",
        f"The report contains {len(contexts)} distinct link contexts; the same source may appear in several claims.",
        "This check records which cited pages were read. Assess each source's reliability and whether it supports the claim.",
    ]
    if unconfirmed:
        lines.extend(["**Links without a confirmed page read**", "\n".join(
            f"- {_as_code(url)}" for url in unconfirmed
        )])
    if excerpts:
        lines.extend([
            "**Retrieved excerpts for manual review**",
            "Up to six distinct citation contexts are shown with excerpts selected by word overlap. "
            "An excerpt may support, contradict, or be unrelated to a claim. This is not a factual verification score.",
            "\n".join(f"- {_as_code(url)} — Report context: {_as_code(context[:500])} — Source excerpt: {_as_code(excerpt)}"
                      for url, context, excerpt in excerpts),
        ])
    return report.rstrip() + "\n\n" + "\n\n".join(lines) + "\n"
