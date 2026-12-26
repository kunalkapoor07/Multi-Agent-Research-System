import ipaddress
import os
import socket
from urllib.parse import urljoin

import requests
import urllib3
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from tavily import TavilyClient
from urllib3.exceptions import ConnectTimeoutError, HTTPError
from urllib3.util import parse_url

load_dotenv()

MAX_PAGE_CHARS = 15_000
MAX_PAGE_BYTES = 3_000_000
MAX_REDIRECTS = 5
SEARCH_REQUEST_TIMEOUT_SECONDS = 15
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
            max_results=5,
            timeout=SEARCH_REQUEST_TIMEOUT_SECONDS,
        )
    except Exception as e:
        raise SearchError(f"The web search failed ({type(e).__name__}).") from e

    # Keep untrusted snippets on their own lines so they cannot manufacture a
    # fake URL record that the source reader might treat as a search result.
    results = []
    for result in response.get("results", [])[:5]:
        url = result.get("url", "")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")) or any(c.isspace() for c in url):
            continue
        title = " ".join(str(result.get("title", "")).split())[:400]
        content = " ".join(str(result.get("content", "")).split())[:1800]
        results.append(f"Title: {title}\nURL: {url}\nContent: {content}")
    return "\n\n---\n\n".join(results) or "No results found."


def _public_addresses(host: str, port: int) -> list[str]:
    """Resolve once and reject the entire result if any address is nonpublic."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as e:
        raise ValueError("the address could not be found") from e
    addresses = []
    for entry in found:
        ip = ipaddress.ip_address(entry[4][0].split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global or ip.is_multicast:
            raise ValueError("the address is not on the public internet")
        if str(ip) not in addresses:
            addresses.append(str(ip))
    if not addresses:
        raise ValueError("the address could not be found")
    return addresses


def _open_page(url: str) -> tuple[bytes, str | None, str | None]:
    parts = parse_url(url)
    if parts.scheme not in ("http", "https") or not parts.host or parts.auth is not None:
        raise ValueError("only http and https addresses without credentials are allowed")

    secure = parts.scheme == "https"
    host = parts.host.strip("[]")
    port = parts.port if parts.port is not None else (443 if secure else 80)
    if not 0 < port <= 65535:
        raise ValueError("invalid port")

    for address in _public_addresses(host, port):
        # Keep the original HTTP and TLS identity when connecting to the checked IP.
        if secure:
            pool = urllib3.HTTPSConnectionPool(
                address,
                port,
                server_hostname=host,
                assert_hostname=host,
                cert_reqs="CERT_REQUIRED",
                ca_certs=requests.certs.where(),
            )
        else:
            pool = urllib3.HTTPConnectionPool(address, port)
        try:
            with pool, pool.urlopen(
                "GET",
                parts.request_uri,
                headers={"Host": parts.netloc, "User-Agent": "Mozilla/5.0"},
                timeout=urllib3.Timeout(connect=15, read=15),
                assert_same_host=False,
                redirect=False,
                retries=False,
                preload_content=False,
            ) as response:
                if location := response.get_redirect_location():
                    return b"", None, location
                if response.status >= 400:
                    raise ValueError(f"HTTP status {response.status}")
                content_type = response.headers.get("content-type", "text/html").lower()
                if not any(kind in content_type for kind in ("html", "text/", "xml")):
                    raise ValueError("it is not a web page")
                encoding = requests.utils.get_encoding_from_headers(response.headers)
                body = response.read(MAX_PAGE_BYTES, decode_content=True)
                return body, encoding if "charset" in content_type else None, None
        except ConnectTimeoutError:
            continue
    raise ValueError("the address could not be reached")


def fetch_page(url: str) -> tuple[bytes, str | None]:
    """Download a page, checking every redirect before following it."""

    for _ in range(MAX_REDIRECTS + 1):
        body, encoding, location = _open_page(url)
        if location is None:
            return body, encoding
        url = urljoin(url, location)
    raise ValueError("it redirects too many times")


def scrape_url(url: str) -> str:
    """Scrape text from a webpage."""

    try:
        body, encoding = fetch_page(url)
    except (ValueError, HTTPError) as e:
        reason = str(e) if type(e) is ValueError else type(e).__name__
        return f"{SCRAPE_FAILED}: {reason}. Try another source."

    soup = BeautifulSoup(body, "html.parser", from_encoding=encoding)
    for element in soup(["script", "style", "nav", "footer", "header"]):
        element.decompose()

    text = soup.get_text(separator=" ", strip=True)
    return text[:MAX_PAGE_CHARS] or f"{SCRAPE_FAILED}: it has no text. Try another source."
