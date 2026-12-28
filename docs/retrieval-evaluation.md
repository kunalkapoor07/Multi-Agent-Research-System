# Offline retrieval evaluation

Run the progression check with `python -m unittest discover -s tests -p test_retrieval_benchmark.py -v` from the repository root. To print every ranking and the aggregate statistics on Unix, run `PYTHONPATH=. python tests/test_retrieval_benchmark.py`.

The retrieval module ranks bounded passages without an API call. Compared with the previous exact-term weighted-overlap approach, it adds:

- BM25-style length normalization and term frequency saturation.
- Partial character-trigram matching for longer alphabetic spelling and inflection variants.
- Adjacent query term matching to break word-overlap ties.
- Unicode compatibility normalization while keeping numbers and short acronyms exact.

Eight **synthetic, author-labeled regression cases** each designate one relevant source among three short excerpts. They cover British/American spelling, phrase cohesion, precise years, and exact vocabulary. The baseline is the previous weighted-overlap algorithm applied to the same short excerpts, with the same fallback ordering.

| Ranking metric | Previous | Current |
| --- | ---: | ---: |
| Hit@1 | 4/8 (50%) | 8/8 (100%) |
| Mean reciprocal rank | 0.75 | 1.00 |

These cases were constructed to exercise the intended behavior; they are not independent web-scale evaluations or proof of model accuracy. They are small, deterministic regression checks. The benchmark does not measure fact verification, source credibility, semantic entailment, contradiction resolution, or production latency. Fuzzy word matches can be misleading; report writers still need to contrast claims with actual evidence.

## Real claims

`python -m evaluation.scifact` ranks 5,183 research abstracts for the 188 answerable claims in the SciFact development set.

| Right paper | This project | Plain BM25 |
| --- | ---: | ---: |
| Ranked first | 136 | 135 |
| In the first four | 163 | 161 |

The two are level. The spelling and phrase steps help on the small cases above but make no clear difference here. Abstracts are not web pages, and no dense embedding baseline has been run.
