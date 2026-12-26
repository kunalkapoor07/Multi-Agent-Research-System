"""Check whether report links match pages retrieved during the run."""

from urllib.parse import urlsplit

from markdown_it import MarkdownIt


_markdown = MarkdownIt("commonmark")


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


def _report_links(report: str):
    for token in _markdown.parse(report):
        for child in token.children or ():
            if child.type == "link_open":
                url = child.attrGet("href")
                if url and url.lower().startswith(("http://", "https://")):
                    yield url


def _as_code(url: str) -> str:
    # Some URLs contain backticks. Select a delimiter absent from the address.
    delimiter = "`"
    while delimiter in url:
        delimiter += "`"
    return f"{delimiter} {url} {delimiter}"


def append_citation_audit(report: str, pages: list[dict]) -> str:
    """Append provenance for unique external links in the report."""
    read = {_url_key(page["url"]) for page in pages} - {None}
    confirmed = 0
    unconfirmed = []
    seen = set()
    for url in _report_links(report):
        key = _url_key(url)
        identity = key if key is not None else url
        if identity in seen:
            continue
        seen.add(identity)
        if key in read:
            confirmed += 1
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
    return report.rstrip() + "\n\n" + "\n\n".join(lines) + "\n"
