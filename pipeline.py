"""The research pipeline, shared by the web app (app.py) and the command line."""
import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from checkpoint import load_checkpoint, save_checkpoint
from citations import append_citation_audit
from claims import check_claims, feedback_for
from model_config import ModelConfigurationError
from retrieval import retrieve_passages
from tools import SCRAPE_FAILED, SearchError, web_search

MAX_SEARCH_QUERIES = 3
MAX_SEARCH_QUERY_LENGTH = 400

STEPS = {
    "plan": ("Research Plan", "Breaks the topic into focused search queries"),
    "search": ("Web Search", "Runs the planned searches concurrently"),
    "reader": ("Reader Agent", "Reads the most relevant pages"),
    "draft": ("Writer Chain", "Drafts the full research report"),
    "critic": ("Critic Chain", "Reviews & scores the draft"),
    "report": ("Final Revision", "Improves the report from the review"),
}


class EmptyReplyError(Exception):
    """The model returned no text."""


def _search_queries(topic: str, response: str) -> list[str]:
    queries = []
    seen = set()
    for line in response.splitlines():
        query = " ".join(re.sub(r"^\s*(?:(?:[-*•]|\d+[.)])\s+)?", "", line).split())
        if query and len(query) <= MAX_SEARCH_QUERY_LENGTH and query.casefold() not in seen:
            queries.append(query)
            seen.add(query.casefold())
        if len(queries) == MAX_SEARCH_QUERIES:
            break
    return queries or [" ".join(topic.split())[:MAX_SEARCH_QUERY_LENGTH]]


def edited_queries(text: str) -> list[str]:
    """The searches a person typed, one on each line. Empty when none is usable."""
    return _search_queries("", text) if text.strip() else []


def _run_searches(state: dict) -> tuple[str, str]:
    queries = state["plan"]
    completed = state.setdefault("completed_searches", {})
    pending = [query for query in queries if query not in completed]
    failures = []
    if pending:
        with ThreadPoolExecutor(max_workers=len(pending)) as executor:
            searches = {query: executor.submit(web_search, query) for query in pending}
            for query, future in searches.items():
                try:
                    completed[query] = future.result()
                except SearchError as error:
                    failures.append(error)

    results = [
        completed[query]
        for query in queries
        if query in completed and re.search(r"^URL: https?://\S+", completed[query], re.MULTILINE)
    ]
    if not results:
        if failures:
            raise failures[0]
        completed.clear()
        raise SearchError("The web search found nothing on this topic.")

    summary = f"{len(results)} of {len(queries)} planned searches returned sources."
    if failures:
        summary += f" {len(failures)} failed."
    return summary, "\n\n---\n\n".join(results)


def _run_agent(agent, prompt: str) -> tuple[str, list]:
    messages = agent.invoke({"messages": [("user", prompt)]}, {"recursion_limit": 25})["messages"]
    return messages[-1].text, messages


def _pages_read(messages: list) -> list[dict]:
    """The pages the reader opened successfully, with their original text."""
    urls = {
        call["id"]: call["args"].get("url", "")
        for message in messages if message.type == "ai"
        for call in message.tool_calls
    }
    return [
        {"url": urls.get(message.tool_call_id, ""), "text": message.text}
        for message in messages
        if message.type == "tool" and message.status != "error" and not message.text.startswith(SCRAPE_FAILED)
    ]


def _research_text(topic: str, state: dict) -> str:
    passages = retrieve_passages(topic, state["pages"])
    excerpts = "\n\n".join(f"PAGE: {passage['url']}\n{passage['text']}" for passage in passages)
    return (
        f"SEARCH SUMMARY:\n{state['search']}\n\n"
        f"SEARCH RESULTS:\n{state['search_results']}\n\n"
        f"READER'S NOTES:\n{state['reader']}\n\n"
        f"RELEVANT EXCERPTS FROM PAGES READ:\n{excerpts or 'No page excerpts are available.'}"
    )


def _stream(step: str, chain, inputs: dict, state: dict):
    text = ""
    for chunk in chain.stream(inputs):
        text += chunk
        if chunk:
            yield step, "text", text
    if not text.strip():
        raise EmptyReplyError
    state[step] = text


def run_research(topic: str, state: dict, pause_after_plan: bool = False):
    """Run every step that is not in `state` yet, and store each result there.

    Yields (step, status, text). Status is "running", "text" (the text so far) or "done".
    After a failure, call it again with the same state to carry on from the failed step.
    With `pause_after_plan`, stop once the searches are planned so that a person can edit state["plan"].
    """
    # A completed checkpoint can be exported without any provider credentials.
    if "report" in state and "critic" in state and all(key in state for key in ("search", "reader", "draft")):
        return
    # Imported here because agents.py needs an API key as soon as it loads
    from agents import build_reader_agent, critic_chain, planner_chain, revision_chain, writer_chain

    if "search" not in state:
        if "plan" not in state:
            yield "plan", "running", ""
            state["plan"] = _search_queries(topic, planner_chain.invoke({"topic": topic}))
            yield "plan", "done", ""
            if pause_after_plan:
                return
        yield "search", "running", ""
        summary, results = _run_searches(state)
        state["search_results"] = results
        state["search"] = summary
        yield "search", "done", ""

    if "reader" not in state:
        yield "reader", "running", ""
        notes, messages = _run_agent(
            build_reader_agent(state["search_results"]),
            f"Topic: {topic}\n\nSearch Results:\n{state['search_results']}"
        )
        state["pages"] = _pages_read(messages)
        state["reader"] = notes
        yield "reader", "done", ""

    inputs = {"topic": topic, "research": _research_text(topic, state)}

    if "draft" not in state:
        yield "draft", "running", ""
        yield from _stream("draft", writer_chain, inputs, state)
        yield "draft", "done", ""

    if "critic" not in state:
        yield "critic", "running", ""
        yield from _stream("critic", critic_chain, {**inputs, "report": state["draft"]}, state)
        yield "critic", "done", ""

    if "report" not in state:
        yield "report", "running", ""
        feedback = state["critic"] + feedback_for(check_claims(state["draft"], state["pages"]))
        # A report is complete only after the citation audit succeeds.
        revision = {}
        yield from _stream(
            "report", revision_chain, {**inputs, "report": state["draft"], "feedback": feedback}, revision
        )
        state["report"] = append_citation_audit(revision["report"], state["pages"])
        yield "report", "done", ""


def explain_error(error: Exception) -> str:
    """A short message for people, without internal details."""
    if isinstance(error, ModelConfigurationError):
        return str(error)
    if isinstance(error, SearchError):
        return f"{error} No report was written, because it would have no sources."
    if isinstance(error, EmptyReplyError):
        return "The AI model returned an empty reply."
    status = getattr(error, "status_code", None)
    if status in (401, 403):
        return "The AI provider rejected the API key."
    if status == 429:
        return "The AI provider's rate or spending limit was reached. Wait a minute and try again."
    if status == 400 and "credit" in str(error).lower():
        return "The AI provider account is out of credit."
    if status and status >= 500:
        return "The AI provider is having problems right now."
    if "timeout" in type(error).__name__.lower() or "connection" in type(error).__name__.lower():
        return "The connection to the AI provider failed."
    return "Something went wrong during the research."


def score_of(feedback: str) -> str | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10\b", feedback)
    return f"{match[1]}/10" if match else None


def report_file_name(topic: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:60].strip("-")
    return f"{slug or 'research'}-report.md"


def main():
    parser = argparse.ArgumentParser(description="Research a topic and write a report.")
    parser.add_argument("topic", nargs="?", help="what to research (asked for if left out)")
    parser.add_argument("--out", type=Path, help="save the report to this file")
    parser.add_argument("--checkpoint", type=Path, help="opt-in local JSON state; resume the same topic on retry")
    args = parser.parse_args()

    topic = (args.topic if args.topic is not None else input("\n Enter a research topic : ")).strip()
    if not topic:
        parser.error("the topic is empty")

    state = {}
    if args.checkpoint:
        if args.out and args.out.resolve() == args.checkpoint.resolve():
            parser.error("--out and --checkpoint must be different files")
        try:
            if args.checkpoint.exists():
                state = load_checkpoint(args.checkpoint, topic)
            else:
                save_checkpoint(args.checkpoint, topic, state)
        except (OSError, ValueError) as error:
            parser.error(f"Cannot open checkpoint: {error}")
    try:
        for step, status, _ in run_research(topic, state):
            if status == "running":
                print(f"{STEPS[step][0]} is working ...", flush=True)
            elif status == "done" and args.checkpoint:
                save_checkpoint(args.checkpoint, topic, state)
    except (Exception, KeyboardInterrupt) as e:
        if args.checkpoint:
            try:
                save_checkpoint(args.checkpoint, topic, state)
            except (OSError, ValueError) as error:
                print(f"Could not save checkpoint: {error}")
        message = "Research interrupted." if isinstance(e, KeyboardInterrupt) else explain_error(e)
        raise SystemExit(f"\n{message} ({type(e).__name__})")

    print(f"\n{state['report']}\n\n{'=' * 50}\nCritic's review of the draft\n\n{state['critic']}")
    if args.out:
        args.out.write_text(state["report"], encoding="utf-8")
        print(f"\nSaved to {args.out}")


if __name__ == "__main__":
    main()
