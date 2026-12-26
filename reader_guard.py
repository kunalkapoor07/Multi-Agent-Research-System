"""Bound source-reader tool calls independently of model instructions."""
import re
from threading import Lock

from tools import SCRAPE_FAILED, scrape_url

MAX_READER_FETCHES = 5


def build_source_reader(search_results: str):
    """Create the run-scoped reader tool from the exact search-result URLs."""
    allowed = set(re.findall(r"^URL: (https?://\S+)$", search_results, flags=re.MULTILINE))
    cache = {}
    attempts = 0
    lock = Lock()

    def read_source(url: str) -> str:
        """Read an exact URL from the current run's search results."""
        nonlocal attempts
        # Holding the lock also prevents concurrent duplicate fetches.
        with lock:
            if url not in allowed:
                return f"{SCRAPE_FAILED}: URL was not in the current search results."
            if url in cache:
                return cache[url]
            if attempts >= MAX_READER_FETCHES:
                return f"{SCRAPE_FAILED}: source-read budget reached."
            attempts += 1
            cache[url] = scrape_url(url)
            return cache[url]

    return read_source
