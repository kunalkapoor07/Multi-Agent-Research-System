"""Compare the research pipeline with one call to the same model.

    python -m evaluation.compare --limit 2      # a cheap first try
    python -m evaluation.compare                # all 20 questions

This calls paid services and needs the same keys as the app. Results are added to
evaluation/results.json after every question, so an interrupted run carries on.
"""
import argparse
import json
import re
import time
from pathlib import Path
from statistics import mean

from claims import FOUND, NEEDS_A_LOOK, UNREAD, check_claims
from pipeline import explain_error, run_research
from tools import SCRAPE_FAILED, scrape_url

FOLDER = Path(__file__).parent
QUESTIONS = json.loads((FOLDER / "questions.json").read_text(encoding="utf-8"))["questions"]
MAX_OPENED = 15


def with_pipeline(topic):
    state = {}
    for _ in run_research(topic, state):
        pass
    return state["report"], state["pages"]


def with_one_call(topic):
    from agents import llm
    return llm.invoke(f"Write a detailed, factual research report in Markdown on: {topic}. "
                      "Cite each source as a Markdown link.").text, []


def open_cited(report, pages):
    """The pages read, plus any other page the report cites, so both methods are checked the same way."""
    unread = dict.fromkeys(claim.url for claim in check_claims(report, pages) if claim.label == UNREAD)
    opened = [{"url": url, "text": scrape_url(url)} for url in list(unread)[:MAX_OPENED]]
    return pages + [page for page in opened if not page["text"].startswith(SCRAPE_FAILED)]


def measure(question, method):
    from langchain_core.callbacks import get_usage_metadata_callback
    start = time.perf_counter()
    with get_usage_metadata_callback() as usage:
        report, pages = method(question["topic"])
    seconds = round(time.perf_counter() - start, 1)
    claims = check_claims(report, open_cited(report, pages))
    return {
        "facts": sum(bool(re.search(fact, report, re.IGNORECASE)) for fact in question["facts"]) / len(question["facts"]),
        "statements": len(claims),
        "wording_found": sum(claim.label == FOUND for claim in claims),
        "need_a_look": sum(claim.label in NEEDS_A_LOOK for claim in claims),
        "seconds": seconds,
        "tokens": sum(model["total_tokens"] for model in usage.usage_metadata.values()),
        "report": report,
    }


def summary(results):
    lines = ["| Measure | Pipeline | One call |", "| --- | ---: | ---: |"]
    done = [row for row in results.values() if row.keys() >= {"pipeline", "one_call"}]
    if not done:
        return "No question has results for both methods yet."
    for name, title in (("facts", "Expected facts mentioned (share)"), ("statements", "Checked statements per report"),
                        ("wording_found", "Wording found on the page cited"), ("seconds", "Seconds"), ("tokens", "Tokens")):
        lines.append(f"| {title} | " + " | ".join(f"{mean(row[m][name] for row in done):,.2f}" for m in ("pipeline", "one_call")) + " |")
    return f"{len(done)} questions. Each figure is a mean per question.\n\n" + "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=len(QUESTIONS), help="how many questions to run")
    parser.add_argument("--out", type=Path, default=FOLDER / "results.json")
    args = parser.parse_args()
    results = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    for question in QUESTIONS[:args.limit]:
        row = results.setdefault(question["topic"], {})
        for name, method in (("pipeline", with_pipeline), ("one_call", with_one_call)):
            if name in row:
                continue
            print(f"{question['topic']}: {name}", flush=True)
            try:
                row[name] = measure(question, method)
            except Exception as error:
                raise SystemExit(f"Stopped: {explain_error(error)} ({type(error).__name__}). Run it again to carry on.")
            args.out.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(summary(results))


if __name__ == "__main__":
    main()
