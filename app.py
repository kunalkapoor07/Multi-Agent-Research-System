import base64
import hmac
import os
import re
import time
import traceback
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from langchain_core.callbacks import get_usage_metadata_callback

from claims import FOUND, NEEDS_A_LOOK, check_claims
from history_archive import MAX_ARCHIVE_BYTES, export_history, import_history, merge_history
from model_config import ModelConfigurationError, estimated_cost, research_provider
from pipeline import STEPS, edited_queries, explain_error, report_file_name, run_research, score_of
from report_export import report_pdf
from sample_report import SAMPLE_TOPIC, example_results

load_dotenv()
st.set_page_config(page_title="ResearchMind", page_icon=":material/travel_explore:", layout="wide")
st.html(Path(__file__).with_name("workspace.css"))

for key, value in {
    "results": {}, "history": [], "running": False, "error": "", "failed_step": "",
    "run_failed": False, "topic": "", "topic_draft": "", "unlocked": False,
    "review_plan": False,
}.items():
    st.session_state.setdefault(key, value)


def download_report(report: str, file_name: str):
    """Keep downloads inline so a second Vercel instance need not serve the file."""
    data = base64.b64encode(report.encode("utf-8")).decode("ascii")
    pdf_data = base64.b64encode(report_pdf(report)).decode("ascii")
    pdf_name = file_name.removesuffix(".md") + ".pdf"
    st.iframe(f"""
    <style>
        :root {{ color-scheme: dark; }}
        body {{ margin: 0; display: flex; flex-wrap: wrap; gap: 0.45rem; }}
        a {{ display: inline-block; padding: 0.45rem 0.5rem;
            border: 1px solid #405369; border-radius: 0.5rem;
            background: #142032; color: #e9eff9; font: 0.9rem system-ui; text-decoration: none; }}
        a:hover, a:focus-visible {{ border-color: #79f0d0; text-decoration: underline; }}
    </style>
    <a download="{escape(file_name, quote=True)}" href="data:text/markdown;charset=utf-8;base64,{data}">Download Markdown</a>
    <a download="{escape(pdf_name, quote=True)}" href="data:application/pdf;base64,{pdf_data}">Download PDF</a>
    """, height=46, alt="Download the report in Markdown or PDF")


def change_view(view):
    st.session_state.workspace_view = view


def remember_question():
    st.session_state.topic_draft = st.session_state.topic_input


def remember_plan_choice():
    st.session_state.review_plan = st.session_state.review_plan_input


def choose_question(question):
    st.session_state.topic_input = st.session_state.topic_draft = question


def start_research():
    remember_question()
    question = st.session_state.topic_draft.strip()
    if not question:
        st.session_state.error = "Please enter a research topic first."
        return
    missing_keys = [
        " or ".join(names)
        for names in (("OPENAI_API_KEY", "ANTHROPIC_API_KEY"), ("TAVILY_API_KEY",))
        if not any(os.getenv(name) for name in names)
    ]
    if missing_keys:
        st.session_state.error = f"Research is not available yet. Missing settings: {', '.join(missing_keys)}."
        return
    try:
        research_provider()
    except ModelConfigurationError as error:
        st.session_state.error = f"Research is not available yet. {error}"
        return
    st.session_state.topic = question
    st.session_state.results = {}
    st.session_state.error = st.session_state.failed_step = ""
    st.session_state.run_failed = False
    st.session_state.running = True


def run_edited_plan():
    queries = edited_queries(st.session_state.plan_input)
    if not queries:
        st.session_state.error = "Enter at least one search."
        return
    st.session_state.results["plan"] = queries
    retry_research()


def retry_research():
    st.session_state.error = st.session_state.failed_step = ""
    st.session_state.run_failed = False
    st.session_state.running = True


def remember_report():
    history = st.session_state.history
    history.insert(0, {
        "topic": st.session_state.topic,
        "finished": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "report": st.session_state.results["report"],
    })
    del history[10:]
    st.session_state.pop("history_selection", None)


def show_usage(results):
    totals = results["token_usage"]
    first, second = st.columns(2)
    first.metric("Input tokens", f"{totals['input_tokens']:,}")
    second.metric("Output tokens", f"{totals['output_tokens']:,}")
    reported_models = results.get("reported_models", ())
    if reported_models:
        st.caption(f"Reported models · {', '.join(sorted(reported_models))}")
    if len(reported_models) > 1:
        st.caption("Cost estimate unavailable because multiple models reported usage and only one price is configured per token type.")
    elif (cost := estimated_cost(**totals)) is not None:
        st.caption(f"Estimated model cost · ${cost:,.6f} USD")
    if results.get("seconds"):
        minutes, seconds = divmod(round(results["seconds"]), 60)
        st.caption(f"Time taken · {minutes} min {seconds} s")
    st.caption("Usage includes tokens reported by the model provider. Estimates exclude search charges and billing adjustments.")


def show_evidence(results):
    if results.get("plan"):
        st.markdown("**Search queries**")
        for query in results["plan"]:
            st.text(query)
    if results.get("search"):
        st.markdown("**Search summary**")
        st.markdown(results["search"])
    if results.get("reader"):
        st.markdown("**Reader notes**")
        st.markdown(results["reader"])
    if results.get("pages"):
        st.markdown("**Source excerpts**")
    for page in results.get("pages", []):
        with st.container(border=True):
            st.text(page["url"])
            st.text(page["text"][:2000])


def marked(passage, terms):
    """The passage as HTML, with the words it shares with the statement marked."""
    if not terms:
        return escape(passage)
    pattern = rf"(?<![^\W_])({'|'.join(re.escape(term) for term in sorted(terms, key=len, reverse=True))})(?![^\W_])"
    return "".join(f"<mark>{escape(part)}</mark>" if i % 2 else escape(part)
                   for i, part in enumerate(re.split(pattern, passage, flags=re.IGNORECASE)))


def show_claims(claims):
    unclear = [claim for claim in claims if claim.label in NEEDS_A_LOOK]
    st.write(f"{len(claims) - len(unclear)} of {len(claims)} statements share most of their words and figures with the page they cite. "
             "Read the passage beside each one, because matching words do not prove a statement.")
    choice = st.radio("Show", ["Needs a look", "All statements"], index=0 if unclear else 1,
                      horizontal=True, label_visibility="collapsed", key="claim_filter")
    shown = unclear if choice == "Needs a look" else claims
    if not shown:
        st.info("No statement needs a closer look.")
    rows = []
    for claim in shown:
        source = (f'<a href="{escape(claim.url)}" target="_blank" rel="noopener noreferrer">{escape(claim.url)}</a>'
                  if claim.url else "This statement gives a figure without a source.")
        passage = f"<blockquote>{marked(claim.passage, claim.terms)}</blockquote>" if claim.passage else ""
        rows.append(f'<li><div><span class="rm-label{" found" if claim.label == FOUND else ""}">{claim.label}</span>'
                    f"<p>{escape(claim.text)}</p></div><div>{passage}<small>{source}</small></div></li>")
    if rows:
        st.html(f'<ul class="rm-claims">{"".join(rows)}</ul>')


def show_report(results, topic):
    final = results.get("report")
    if not final:
        st.info("Draft report. The final revision is pending.")
    views = ["Report"]
    claims = check_claims(final or results["draft"], results.get("pages", []))
    if claims:
        views.append("Claims")
    if any(key in results for key in ("search", "plan", "reader", "pages")):
        views.append("Evidence")
    if results.get("critic"):
        views.append("Draft review")
    if results.get("token_usage"):
        views.append("Model usage")

    tabs = dict(zip(views, st.tabs(views, key="report_tabs")))
    with tabs["Report"]:
        download_report(final or results["draft"], report_file_name(topic))
        with st.container(key="rm_report_body"):
            st.markdown(final or results["draft"])
    if "Claims" in tabs:
        with tabs["Claims"]:
            show_claims(claims)
    if "Evidence" in tabs:
        with tabs["Evidence"]:
            show_evidence(results)
    if "Draft review" in tabs:
        with tabs["Draft review"]:
            if score := score_of(results["critic"]):
                st.caption(f"Draft score · {score}")
            st.markdown(results["critic"])
    if "Model usage" in tabs:
        with tabs["Model usage"]:
            show_usage(results)


access_code = os.getenv("ACCESS_CODE", "").strip()
can_research = not access_code or st.session_state.unlocked
pages = ["Research", "Example report"]
if can_research:
    pages.append("History")
brand, navigation = st.columns([1, 1], gap="small", vertical_alignment="center")
with brand:
    st.html('<div class="rm-brand"><span class="rm-mark" aria-hidden="true">✦</span>ResearchMind</div>')
with navigation:
    with st.container(horizontal=True, horizontal_alignment="right"):
        view = st.segmented_control(
            "Workspace", pages, default="Research", key="workspace_view",
            label_visibility="collapsed", disabled=st.session_state.running,
        ) or "Research"

if view == "Example report":
    st.header("Example report")
    st.info("This offline example uses fictional sources and makes no API calls.")
    show_report(example_results(), SAMPLE_TOPIC)
    st.stop()

if view == "Research":
    st.html("""
        <section class="rm-hero">
            <div class="rm-orbits" aria-hidden="true"><div class="rm-orbit"></div></div>
            <div>
                <h1>Turn questions into cited reports.</h1>
                <p>Run a structured search, inspect the sources, and export your findings.</p>
            </div>
        </section>
    """)

if not can_research:
    with st.container(key="rm_access", width=580):
        st.header("Unlock live research")
        st.write("Enter the workspace access code. The example report is available without a code.")
        with st.form("access", border=False):
            entered = st.text_input("Access Code", type="password")
            if st.form_submit_button("Continue", type="primary"):
                if hmac.compare_digest(entered.strip().encode(), access_code.encode()):
                    st.session_state.unlocked = True
                    st.rerun()
                time.sleep(1)
                st.error("That code is not right.")
    st.stop()

if view == "History":
    st.header("Research history")
    st.caption("Up to 10 completed reports stay available while this browser session is connected. Download an archive and restore it in another session to keep a private copy.")
    history = st.session_state.history
    with st.expander("Save or restore history", expanded=not history):
        st.caption("Archives include private research topics and report text. Store them securely and only restore files you trust to a trusted deployment: restoration uploads the file into this app session. It does not run AI or web searches.")
        if history:
            try:
                archive_data = base64.b64encode(export_history(history)).decode("ascii")
                st.iframe(f'''<a download="researchmind.history.json" href="data:application/json;base64,{archive_data}" style="font: 0.95rem system-ui; color:#79f0d0">Download history archive (JSON)</a>''', height=36, alt="Download history archive")
            except ValueError as error:
                st.warning(str(error))
        upload = st.file_uploader("Restore a history archive", type=["json"], max_upload_size=4, key="history_archive")
        if upload is not None and st.button("Restore reports", key="restore_history"):
            try:
                if upload.size > MAX_ARCHIVE_BYTES:
                    raise ValueError("Archive exceeds the 4 MiB limit.")
                restored = import_history(upload.getvalue())
                history[:] = merge_history(history, restored)
                st.session_state.pop("history_selection", None)
                st.success(f"History restored. {len(history)} distinct reports available; current-session reports retained first.")
            except ValueError as error:
                st.error(str(error))
    if not history:
        st.info("Completed live reports will appear here.")
        st.button("Start research", on_click=change_view, args=("Research",))
        st.stop()
    with st.popover("Clear history"):
        st.write("Remove all saved reports from this browser session?")
        if st.button("Remove saved reports"):
            history.clear()
            st.session_state.pop("history_selection", None)
            st.rerun()
    selection = st.selectbox(
        "Completed report", range(len(history)),
        format_func=lambda index: f"{history[index]['topic']} · {history[index]['finished']}",
        index=None, key="history_selection",
    )
    if selection is not None:
        saved = history[selection]
        download_report(saved["report"], report_file_name(saved["topic"]))
        st.markdown(saved["report"])
    st.stop()

running = st.session_state.running
results = st.session_state.results
main, progress_panel = st.columns([1.65, 1], gap="medium")
with main:
    with st.container(key="rm_question_card"):
        st.header("Start a research run")
        st.session_state.setdefault("topic_input", st.session_state.topic_draft)
        st.text_input(
            "Research Topic", key="topic_input",
            placeholder="How well do heat pumps work in cold climates?",
            max_chars=300, disabled=running, on_change=remember_question,
        )
        st.button(
            "Researching…" if running else "Run Research Pipeline",
            key="run_research_button", type="primary", icon=":material/travel_explore:",
            on_click=start_research, disabled=running, width="stretch",
        )
        st.checkbox("Let me edit the searches before they run", key="review_plan_input",
                    value=st.session_state.review_plan, disabled=running, on_change=remember_plan_choice)
        with st.container(horizontal=True, gap="small"):
            for question in ("Heat pumps in public libraries", "How cities measure tree canopy"):
                st.button(question, on_click=choose_question, args=(question,), disabled=running)
        if not results and not running:
            st.button("Explore an example report", on_click=change_view, args=("Example report",))

    if st.session_state.error:
        st.error(st.session_state.error)
        if st.session_state.run_failed:
            st.button("Try again", on_click=retry_research, help="Resume from the last completed step")

    if results.get("plan") and "search" not in results and not running and not st.session_state.run_failed:
        with st.container(border=True):
            st.subheader("Check the searches")
            st.text_area("One search on each line, up to three", "\n".join(results["plan"]), key="plan_input", height=120)
            st.button("Run these searches", type="primary", on_click=run_edited_plan)

with progress_panel:
    with st.container(key="rm_progress_card"):
        st.subheader("Run progress")
        completed = set(results).intersection(STEPS)
        progress = st.progress(len(completed) / len(STEPS), text=f"{len(completed)} of {len(STEPS)} steps complete")
        cards = {step: st.empty() for step in STEPS}


def show_step(step, state):
    label = {
        "waiting": "Waiting",
        "running": "In progress",
        "done": "Complete",
        "failed": "Needs attention",
    }[state]
    title, _ = STEPS[step]
    cards[step].html(
        f'<div class="rm-step {state}"><strong>{escape(title)}</strong>'
        f'<span class="rm-step-label">{label}</span></div>'
    )


for step in STEPS:
    status = "done" if step in completed else "waiting"
    if step == st.session_state.failed_step:
        status = "failed"
    show_step(step, status)

if running:
    st.info("This usually takes 2 to 3 minutes. Keep this page open.")
    live = st.empty()
    current, last_update, started = None, 0.0, time.monotonic()
    with get_usage_metadata_callback() as usage:
        try:
            for step, status, contents in run_research(
                st.session_state.topic, results, pause_after_plan=st.session_state.review_plan
            ):
                if status == "text":
                    if step in ("draft", "report") and time.monotonic() - last_update > 0.3:
                        live.markdown(contents)
                        last_update = time.monotonic()
                    continue
                show_step(step, status)
                current = step
                if status == "done":
                    completed.add(step)
                    progress.progress(len(completed) / len(STEPS), text=f"{len(completed)} of {len(STEPS)} steps complete")
        except Exception as error:
            traceback.print_exc()
            st.session_state.failed_step = current or ""
            st.session_state.error = explain_error(error)
            st.session_state.run_failed = True
        else:
            if "report" in results:
                remember_report()
    results["seconds"] = results.get("seconds", 0) + time.monotonic() - started
    if usage.usage_metadata:
        totals = results.setdefault("token_usage", {"input_tokens": 0, "output_tokens": 0})
        results.setdefault("reported_models", set()).update(usage.usage_metadata)
        for model_usage in usage.usage_metadata.values():
            for token_type in totals:
                totals[token_type] += model_usage.get(token_type, 0)
    st.session_state.running = False
    st.rerun()

if results.get("report") or results.get("draft"):
    st.divider()
    show_report(results, st.session_state.topic)
elif results:
    if any(key in results for key in ("search", "reader")):
        with st.expander("Evidence collected so far"):
            show_evidence(results)
    if results.get("token_usage"):
        with st.expander("Model usage"):
            show_usage(results)
