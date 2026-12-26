# Offline citation evaluation

Run the benchmark from the repository root.

```sh
python -m unittest discover -s tests -p test_citation_benchmark.py -v
```

The synthetic fixture presents the same claim with five alternatives. One source supports the claim, one withholds the result, one contradicts it, one is unrelated, and one has no reader record. No credentials or network access are needed.

| Measure | Baseline | With evidence excerpts |
| --- | --- | --- |
| Correct read provenance | 5/5 | 5/5 |
| Retrieved source excerpt visible | 0/4 | 4/4 |
| Unreadable source identified | 1/1 | 1/1 |

The relationship labels come from the fixture author. The assertions check read provenance and whether users can inspect retrieved text. They do not score automated claim verification or source credibility. The excerpt picker uses word overlap with local Markdown contexts. Repeated citations in distinct paragraphs now retain separate review contexts; up to six excerpts are displayed. Multiple claims in a single paragraph may still share one context. Users should read the underlying source and check the claim in context.

The critic now sees source excerpts alongside the draft, and is instructed to identify scope, timing, quantity, and contradiction issues. Its judgments are AI-generated, not independently validated. No live model accuracy or source-credibility score is asserted by these offline tests.

A useful paired contribution would add independently labeled examples where two sources disagree, then compare annotations before adding them to the benchmark.
