"""Score the claim comparison on hand-labelled cases. Needs no keys."""
import json
from collections import Counter
from pathlib import Path

from claims import FOUND, check_claims

CASES = json.loads(Path(__file__).with_name("claim_cases.json").read_text(encoding="utf-8"))["cases"]
URL = "https://example.org/source"


def score():
    """How often each label was given to supported and unsupported statements."""
    counts = {True: Counter(), False: Counter()}
    for case in CASES:
        claim, = check_claims(f"{case['claim']} [Source]({URL})", [{"url": URL, "text": case["page"]}])
        counts[case["supported"]][claim.label] += 1
    return counts


if __name__ == "__main__":
    for supported, labels in score().items():
        print(f"{'Supported' if supported else 'Unsupported'} statements: {labels[FOUND]} of {labels.total()} "
              f"labelled '{FOUND}'. All labels: {dict(labels)}")
