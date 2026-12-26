"""Small synthetic ranking regression set; not a claim of semantic accuracy."""

import math
import re
import unittest
from collections import Counter

from retrieval import retrieve_passages

# Order is deliberately varied. The benchmark labels exactly one relevant URL
# per query, so ranking differences are inspectable without an LLM or web calls.
CASES = (
    ("decarbonization", ["A briefing about building maintenance.", "Industrial decarbonisation lowered fuel use.", "A transport overview."], 1),
    ("hospital utilization", ["Hospital kitchens opened a new wing.", "Hospital utilisation measured inpatient demand.", "Hospital staffing notes."], 1),
    ("heat pump performance", ["Heat rises in buildings. The water pump is old. Worker performance was assessed.", "Heat pump performance was measured during winter.", "An unrelated energy report."], 1),
    ("carbon emissions in 2025", ["Carbon emissions in 2020 fell.", "A weather record in 2025.", "Carbon emissions in 2025 increased."], 2),
    ("wildlife migration", ["Wildlife migration data were collected by GPS.", "Animal nutrition was measured.", "A library survey."], 0),
    ("electrification", ["Commercial electrification reduced gas use.", "The annual finance report.", "The committee met."], 0),
    ("groundwater recharge", ["Groundwater supplies were examined.", "Recharge a phone battery daily.", "Groundwater recharge rose after rain."], 2),
    ("renewable energy targets", ["Renewable materials were used in construction. Energy bills rose. Company targets were announced.", "Renewable energy targets were revised to match the grid plan.", "National health policy."], 1),
)
STOP = set("a an and are as at be by for from how in is it of on or that the to was what when where which who why with".split())


def baseline_order(query, pages):
    """Previous ranker: unique exact query terms weighted by document frequency.

    Each fixture is one short passage, so no legacy chunking is necessary.
    """
    terms = set(re.findall(r"[^\W_]+", query.casefold())) - STOP
    matches = [terms & set(re.findall(r"[^\W_]+", page["text"].casefold())) for page in pages]
    frequency = Counter(term for group in matches for term in group)
    weights = {term: 1 + math.log((1 + len(pages)) / (1 + count)) for term, count in frequency.items()}
    ranking = sorted((i for i, group in enumerate(matches) if group),
                     key=lambda i: sum(weights[term] for term in sorted(matches[i])), reverse=True)
    return [pages[i]["url"] for i in (ranking or range(len(pages)))]


def evaluate():
    outcomes = []
    for query, texts, expected in CASES:
        pages = [{"url": f"https://example.org/{i}", "text": text} for i, text in enumerate(texts)]
        relevant = pages[expected]["url"]
        before = baseline_order(query, pages)
        after = [passage["url"] for passage in retrieve_passages(query, pages)]
        outcomes.append({"query": query, "before_rank": before.index(relevant) + 1 if relevant in before else None,
                         "after_rank": after.index(relevant) + 1 if relevant in after else None})
    return outcomes


def summarize(outcomes, key):
    ranks = [outcome[key] for outcome in outcomes]
    return {"hit_at_1": sum(rank == 1 for rank in ranks) / len(ranks),
            "mrr": sum(1 / rank if rank else 0 for rank in ranks) / len(ranks)}


class RetrievalBenchmarkTest(unittest.TestCase):
    def test_ranker_improves_on_explicit_synthetic_cases(self):
        outcomes = evaluate()
        baseline = summarize(outcomes, "before_rank")
        current = summarize(outcomes, "after_rank")
        self.assertGreater(current["hit_at_1"], baseline["hit_at_1"])
        self.assertGreater(current["mrr"], baseline["mrr"])
        self.assertGreaterEqual(current["hit_at_1"], 0.875)

    def test_numbers_match_exactly_and_unrelated_text_is_not_fuzzily_matched(self):
        pages = [{"url": "wrong", "text": "The trial reported 12346 registrations."},
                 {"url": "right", "text": "The trial reported 12345 registrations."}]
        self.assertEqual(retrieve_passages("12345", pages), [pages[1]])

    def test_unicode_compatibility_normalization(self):
        pages = [{"url": "wrong", "text": "Project status only."},
                 {"url": "right", "text": "The measured output was ５００ watts."}]
        self.assertEqual(retrieve_passages("500", pages), [pages[1]])


if __name__ == "__main__":
    results = evaluate()
    for result in results:
        print(result)
    print("Baseline:", summarize(results, "before_rank"))
    print("Current:", summarize(results, "after_rank"))
