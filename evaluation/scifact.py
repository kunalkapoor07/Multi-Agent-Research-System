"""Test the claim comparison and the passage ranking on SciFact, claims checked by scientists.

    python -m evaluation.scifact

It needs no keys. The first run downloads about 3 MB into evaluation/scifact-data, which
Git ignores. SciFact: Wadden et al., 2020, https://github.com/allenai/scifact. Its authors
had no part in this project. The words behind "May say the opposite" were chosen on its
training set. These scores come from the separate development set.
"""
import io
import json
import math
import tarfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import requests

from claims import FOUND, OPPOSITE, _compare
from retrieval import _tokens, retrieve_passages

URL = "https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz"
FOLDER = Path(__file__).with_name("scifact-data")
KINDS = {"SUPPORT": "supports the claim", "CONTRADICT": "contradicts the claim", None: "says neither"}


def load(folder=FOLDER):
    """The claims of the development set, and the title and sentences of every abstract."""
    names = ("claims_dev.jsonl", "corpus.jsonl")
    if not all((folder / name).exists() for name in names):
        answer = requests.get(URL, timeout=60)
        answer.raise_for_status()
        folder.mkdir(exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(answer.content)) as archive:
            for name in names:
                (folder / name).write_bytes(archive.extractfile(f"data/{name}").read())
    claims, papers = ([json.loads(line) for line in (folder / name).open(encoding="utf-8")] for name in names)
    return claims, {paper["doc_id"]: [" ".join(text.split()) for text in (paper["title"], *paper["abstract"])]
                    for paper in papers}


def label_counts(claims, papers):
    """The labels given for each kind of paper, and how often the passage shown holds a sentence the scientists chose."""
    labels, shown = {kind: Counter() for kind in KINDS}, []
    for claim in claims:
        for number in claim["cited_doc_ids"]:
            evidence = claim["evidence"].get(str(number), [])
            title, *sentences = papers[number]
            label, passage, _ = _compare(claim["claim"], " ".join([title, *sentences]))
            labels[evidence[0]["label"] if evidence else None][label] += 1
            if evidence:
                chosen = {sentences[i] for item in evidence for i in item["sentences"]}
                shown.append(any(text in passage or passage in text for text in chosen))
    return labels, shown


def plain_bm25(question, words):
    """Paper numbers in the order of standard BM25, as something to compare with."""
    average = sum(sum(count.values()) for count in words.values()) / len(words)
    scores = Counter()
    for term in set(_tokens(question)):
        having = [number for number, count in words.items() if term in count]
        rarity = math.log(1 + (len(words) - len(having) + 0.5) / (len(having) + 0.5))
        for number in having:
            times, length = words[number][term], sum(words[number].values())
            scores[number] += rarity * times * 2.2 / (times + 1.2 * (0.25 + 0.75 * length / average))
    return [number for number, _ in scores.most_common()]


def _ranks(claims):
    """For each claim, the place of the first right paper in both rankings."""
    _, papers = load()
    pages = [{"url": str(number), "text": " ".join(texts)} for number, texts in papers.items()]
    words = {number: Counter(_tokens(" ".join(texts))) for number, texts in papers.items()}
    places = []
    for claim in claims:
        ours = dict.fromkeys(int(passage["url"]) for passage in retrieve_passages(claim["claim"], pages))
        places.append([next((place for place, number in enumerate(order, 1) if str(number) in claim["evidence"]), math.inf)
                       for order in (list(ours), plain_bm25(claim["claim"], words))])
    return places


def main():
    claims, papers = load()
    labels, shown = label_counts(claims, papers)
    for kind, counts in labels.items():
        print(f"Paper {KINDS[kind]}: {counts[FOUND]} of {counts.total()} labelled '{FOUND}', {counts[OPPOSITE]} '{OPPOSITE}'. All labels: {dict(counts)}")
    print(f"The passage shown holds a sentence the scientists chose: {sum(shown)} of {len(shown)}")
    answerable = [claim for claim in claims if claim["evidence"]]
    with ProcessPoolExecutor() as pool:
        places = [row for part in pool.map(_ranks, [answerable[i::8] for i in range(8)]) for row in part]
    print(f"Finding the right paper among {len(papers):,}, {len(places)} claims:")
    for name, column in zip(("This project", "Plain BM25"), zip(*places)):
        print(f"  {name}: first {sum(place == 1 for place in column)}, in the first four {sum(place <= 4 for place in column)}")


if __name__ == "__main__":
    main()
