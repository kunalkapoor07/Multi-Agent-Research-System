import ipaddress
import os
import socket
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()

MAX_PAGE_CHARS = 15_000
MAX_PAGE_BYTES = 3_000_000
MAX_REDIRECTS = 5
SCRAPE_FAILED = "Could not read this page"


class SearchError(Exception):
    """The web search failed, so there is nothing reliable to write from."""


def web_search(query: str) -> str:
    """Search the web using Tavily."""

    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise SearchError("TAVILY_API_KEY is not set.")

    try:
        response = TavilyClient(api_key=api_key).search(
            query=query,
            search_depth="advanced",
            max_results=5
        )
    except Exception as e:
        raise SearchError(f"The web search failed ({type(e).__name__}).") from e

    results = [
        f"Title: {result.get('title', '')}\n"
        f"URL: {result.get('url', '')}\n"
        f"Content: {result.get('content', '')}"
        for result in response.get("results", [])
    ]
    return "\n\n---\n\n".join(results) or "No results found."


def check_public_url(url: str) -> None:
    """Raise ValueError unless the URL is http(s) and leads to the public internet."""

    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("only http and https addresses are allowed")
    try:
        found = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as e:
        raise ValueError("the address could not be found") from e
    for entry in found:
        ip = ipaddress.ip_address(entry[4][0].split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global or ip.is_multicast:
            raise ValueError("the address is not on the public internet")


def fetch_page(url: str) -> tuple[bytes, str | None]:
    """Download a page, checking every redirect before following it."""

    for _ in range(MAX_REDIRECTS + 1):
        check_public_url(url)
        with requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
            allow_redirects=False,
            stream=True
        ) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            response.raise_for_status()

            content_type = response.headers.get("content-type", "text/html").lower()
            if not any(kind in content_type for kind in ("html", "text/", "xml")):
                raise ValueError("it is not a web page")

            body = b""
            for chunk in response.iter_content(65_536):
                body += chunk
                if len(body) >= MAX_PAGE_BYTES:
                    break
            return body, response.encoding if "charset" in content_type else None
    raise ValueError("it redirects too many times")


def scrape_url(url: str) -> str:
    """Scrape text from a webpage."""

    try:
        body, encoding = fetch_page(url)
    except (ValueError, requests.RequestException) as e:
        reason = str(e) if type(e) is ValueError else type(e).__name__
        return f"{SCRAPE_FAILED}: {reason}. Try another source."

    soup = BeautifulSoup(body, "html.parser", from_encoding=encoding)
    for element in soup(["script", "style", "nav", "footer", "header"]):
        element.decompose()

    text = soup.get_text(separator=" ", strip=True)
    return text[:MAX_PAGE_CHARS] or f"{SCRAPE_FAILED}: it has no text. Try another source."
