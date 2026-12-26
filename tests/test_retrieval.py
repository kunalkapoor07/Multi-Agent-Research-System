import unittest
from collections import Counter

from retrieval import MAX_PASSAGE_CHARS, MAX_PASSAGES, MAX_PASSAGES_PER_PAGE, retrieve_passages


class PassageRetrievalTests(unittest.TestCase):
    def test_preserves_the_source_of_a_relevant_passage_late_in_a_page(self):
        results = retrieve_passages(
            "geothermal reservoir",
            [
                {"url": "https://example.org/menu", "text": "Contact the office for enquiries."},
                {
                    "url": "https://example.org/study",
                    "text": "Navigation and background. " * 100 + "The geothermal reservoir reached 130 degrees.",
                },
            ],
        )

        self.assertEqual({passage["url"] for passage in results}, {"https://example.org/study"})
        self.assertIn("The geothermal reservoir reached 130 degrees.", results[0]["text"])

    def test_bounds_passage_count_length_and_source_share(self):
        pages = [
            {
                "url": f"https://example.org/{index}",
                "text": ("Energy generation " + f"source {index} ") * 150,
            }
            for index in range(9)
        ]
        results = retrieve_passages("Energy generation", pages)

        self.assertEqual(len(results), MAX_PASSAGES)
        self.assertLessEqual(max(len(passage["text"]) for passage in results), MAX_PASSAGE_CHARS)
        counts = Counter(passage["url"] for passage in results)
        self.assertLessEqual(max(counts.values()), MAX_PASSAGES_PER_PAGE)
        self.assertEqual(results, retrieve_passages("Energy generation", pages))

    def test_falls_back_to_one_excerpt_per_page_for_unmatched_topics(self):
        pages = [
            {"url": "https://example.org/a", "text": "A historical account. " * 100},
            {"url": "https://example.org/b", "text": "Background information."},
            {"url": "https://example.org/c", "text": " "},
        ]
        results = retrieve_passages("solar", pages)

        self.assertEqual([passage["url"] for passage in results], [
            "https://example.org/a",
            "https://example.org/b",
        ])
        self.assertTrue(results[0]["text"].startswith("A historical account."))
        self.assertEqual(retrieve_passages("solar", []), [])


if __name__ == "__main__":
    unittest.main()
