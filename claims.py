"""Compare each statement in a report with the page it cites.

This matches words and figures. It cannot tell whether a statement is true, and it
can miss a paraphrase, so every result says what was found and never "verified".
"""
import re
from collections import namedtuple

from citations import _markdown, _url_key
from retrieval import _similarity, _tokens, _trigrams

Claim = namedtuple("Claim", "text url label passage terms")

FOUND = "Wording found"
PARTLY = "Partly found"
OPPOSITE = "May say the opposite"
FIGURE = "Figure not on page"
MISSING = "Wording not found"
UNREAD = "Page not read"
UNCITED = "No source"
NEEDS_A_LOOK = (OPPOSITE, FIGURE, MISSING, UNREAD, UNCITED, PARTLY)

_SKIPPED_SECTIONS = {"sources", "references", "bibliography", "citation check"}
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"'”’)]*\s+(?=[\"'“‘(]*[A-Z0-9])")
_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
_NEGATION = re.compile(r"\b(?:no|not|never|none|neither|without|cannot|fail(?:s|ed)?)\b|n['’]t\b", re.IGNORECASE)
_UP = re.compile(r"\b(?:activat|boost|elevat|enhanc|expand|gain|greater|grew|grow|higher|improv|increas|larger|longer|more"
                 r"|promot|ris(?:e|ing)|rose|strengthen|upregulat)\w*", re.IGNORECASE)
_DOWN = re.compile(r"\b(?:cut|deactivat|declin|decreas|downregulat|drop|fall|fell|fewer|impair|inhibit|less|lose|loss|lost"
                   r"|lower|reduc|short|shr[aiu]nk|smaller|suppress|weaken|worse)\w*", re.IGNORECASE)
# Words in general use, which say little about whether a page covers a statement
_COMMON = frozenset("also be been but can could did do does had has have its may might more most other out over should "
                    "so some such than their them then there these they this those under up were will would".split())


def _sentences(text):
    start = 0
    for match in _SENTENCE_END.finditer(text):
        yield start, match.start()
        start = match.end()
    yield start, len(text)


def _blocks(report):
    """The text of each paragraph or list item, with the position of every web link in it."""
    skipping = heading = False
    for token in _markdown.parse(report):
        if token.type == "heading_open":
            heading = True
        elif token.type == "heading_close":
            heading = False
        elif token.type == "inline" and heading:
            skipping = re.sub(r"[^a-z ]", "", token.content.casefold()).strip() in _SKIPPED_SECTIONS
        elif token.type == "inline" and not skipping:
            text, links, opened = "", [], None
            for child in token.children or ():
                if child.type == "link_open":
                    opened = (len(text), child.attrGet("href") or "")
                elif child.type == "link_close" and opened:
                    if opened[1].lower().startswith(("http://", "https://")):
                        links.append((opened[0], len(text), opened[1]))
                    opened = None
                elif child.type in ("softbreak", "hardbreak"):
                    text += " "
                else:
                    text += child.content if child.type in ("text", "code_inline") else ""
            yield text, links


def _statements(text, links):
    """Pairs of (sentence, web links). A link applies back to the sentences before it."""
    spans = []
    for start, end in _sentences(text):
        for a, b, _ in links:  # "Prices rose. [Source name](...) Wages fell." has no full stop after the link
            if a == start and b < end and re.match(r"\s+[A-Z0-9]", text[b:end]):
                spans.append((start, b))
                start = b
        spans.append((start, end))
    found = []
    for start, end in spans:
        here = [link for link in links if start <= link[0] < end]
        own_words = "".join(char for i, char in enumerate(text[start:end], start)
                            if not any(a <= i < b for a, b, _ in here))
        if here and not _tokens(own_words) and found:  # "Prices rose. [Source name](...)"
            found[-1][1].extend(url for *_, url in here)
        elif _tokens(own_words):
            found.append((text[start:end].strip(), [url for *_, url in here]))
    following = []
    for _, urls in reversed(found):
        if urls:
            following = urls
        else:
            urls.extend(following)
    return found


def _numbers(text):
    return {number.replace(",", "") for number in _NUMBER.findall(text)}


def _terms(text):
    return {word for word in _tokens(_NUMBER.sub(" ", text)) if len(word) > 1 and word not in _COMMON}


def _matched(terms, words):
    return {term: word for term in terms for word in words
            if term == word or _similarity(term, word, _trigrams) >= 0.56}


def _closest(window, words):
    """The sentence with the most matching words."""
    sentences = [window[a:b] for a, b in _sentences(window)]
    return max(sentences, key=lambda sentence: len(_terms(sentence) & set(words.values())), default="")


def _direction(text):
    """1 for only words such as "rose", -1 for only words such as "fell", 0 for both, neither or a sentence with "not"."""
    return 0 if _NEGATION.search(text) else bool(_UP.search(text)) - bool(_DOWN.search(text))


def _compare(text, page_text):
    """The label, the two sentences that match best, and the matching words in them."""
    numbers, terms = _numbers(text), _terms(text)
    page_text = " ".join(page_text.split())
    spans = list(_sentences(page_text))
    best = (-1.0, "", {}, set())
    for i, (start, _) in enumerate(spans):
        window = page_text[start:spans[min(i + 1, len(spans) - 1)][1]][:1000]
        words = _matched(terms, _terms(window))
        figures = numbers & _numbers(window)
        score = (len(words) + 2 * len(figures)) / max(1, len(terms) + 2 * len(numbers))
        if score > best[0]:
            best = (score, window, words, figures)
    _, window, words, figures = best
    closest = _closest(window, words)
    share = len(words) / max(1, len(terms))
    if share < 0.3:
        label = MISSING
    elif numbers - _numbers(page_text):
        label = FIGURE
    elif _direction(text) * _direction(window) < 0:
        label = OPPOSITE
        words = {**words, None: (_UP.search(window) or _DOWN.search(window)).group().casefold()}
    elif share >= 0.6 and figures == numbers and bool(_NEGATION.search(text)) == bool(_NEGATION.search(closest)):
        label = FOUND
    else:
        label = PARTLY
    return label, window, tuple(sorted({*words.values(), *figures}))


def check_claims(report, pages):
    """One Claim for each statement that cites a page or gives a figure."""
    read = {}
    for page in pages:
        if (key := _url_key(page["url"])) is not None:
            read[key] = f"{read.get(key, '')} {page['text']}".strip()
    claims = []
    for text, links in _blocks(report):
        for sentence, urls in _statements(text, links):
            if not urls:
                if _numbers(sentence):
                    claims.append(Claim(sentence, "", UNCITED, "", ()))
                continue
            results = [Claim(sentence, url, *_compare(sentence, read[_url_key(url)]))
                       if _url_key(url) in read else Claim(sentence, url, UNREAD, "", ())
                       for url in dict.fromkeys(urls)]
            order = (FOUND, PARTLY, OPPOSITE, FIGURE, MISSING, UNREAD)
            claims.append(min(results, key=lambda claim: order.index(claim.label)))
    return claims


def feedback_for(claims):
    """Statements the final revision should correct, cite or remove."""
    lines = [f"- {claim.label}: {claim.text}" for claim in claims if claim.label in (OPPOSITE, FIGURE, MISSING, UNREAD, UNCITED)]
    if not lines:
        return ""
    return ("\n\nA text comparison could not match these statements to the page they cite. For each one, correct it, "
            "cite the page that supports it, or remove it:\n" + "\n".join(lines[:20]))
