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
    """Append provenance for unique external links in the report."""
    read = {}
    for page in pages:
        if (key := _url_key(page["url"])) is not None:
            read.setdefault(key, []).append(page)
    confirmed = 0
    unconfirmed = []
    excerpts = []
    seen = set()
    for url, context in _link_contexts(report):
        key = _url_key(url)
        identity = key if key is not None else url
        if identity in seen:
            continue
        seen.add(identity)
        if key in read:
            confirmed += 1
            if len(excerpts) < MAX_CITATION_EXCERPTS:
                passages = retrieve_passages(context, read[key])
                if passages:
                    excerpts.append((url, passages[0]["text"]))
        else:
            unconfirmed.append(url)

    lines = [
        "## Citation check",
        f"The reader retrieved text for {confirmed} of {len(seen)} unique HTTP(S) links in this report.",
        "This check records which cited pages were read. Assess each source's reliability and whether it supports the claim.",
    ]
    if unconfirmed:
        lines.extend(["**Links without a confirmed page read**", "\n".join(
            f"- {_as_code(url)}" for url in unconfirmed
        )])
    if excerpts:
        lines.extend([
            "**Retrieved excerpts for manual review**",
            "Up to six excerpts are selected by word overlap with nearby report text. "
            "An excerpt may support, contradict, or be unrelated to a claim.",
            "\n".join(f"- {_as_code(url)} — {_as_code(excerpt)}" for url, excerpt in excerpts),
        ])
    return report.rstrip() + "\n\n" + "\n\n".join(lines) + "\n"
