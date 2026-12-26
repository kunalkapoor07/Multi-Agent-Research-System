import base64
import hmac
import os
import time
import traceback
from datetime import datetime, timezone
from html import escape

import streamlit as st
from dotenv import load_dotenv
from langchain_core.callbacks import get_usage_metadata_callback
from model_config import ModelConfigurationError, estimated_cost, research_provider

from pipeline import STEPS, explain_error, report_file_name, run_research, score_of
from report_export import report_pdf

load_dotenv()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ResearchMind · AI Research Agent",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Mono:wght@300;400;500&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap');

/* ── Reset & base ── */
html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
    color: #e8e4dc;
}

.stApp {
    background: #0a0a0f;
    background-image:
        radial-gradient(ellipse 80% 50% at 20% -10%, rgba(255,140,50,0.12) 0%, transparent 60%),
        radial-gradient(ellipse 60% 40% at 80% 110%, rgba(255,80,30,0.08) 0%, transparent 55%);
}

/* ── Hide default streamlit chrome ── */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 2rem 3rem 4rem; max-width: 1200px; }

/* ── Hero header ── */
.hero {
    text-align: center;
    padding: 3.5rem 0 2.5rem;
    position: relative;
}
.hero-eyebrow {
    font-family: 'DM Mono', monospace;
    font-size: 0.7rem;
    font-weight: 500;
    letter-spacing: 0.25em;
    text-transform: uppercase;
    color: #ff8c32;
    margin-bottom: 1rem;
    opacity: 0.9;
}
.hero h1 {
    font-family: 'Syne', sans-serif;
    font-size: clamp(1.5rem, 8vw, 5rem);
    white-space: nowrap;
    font-weight: 800;
    line-height: 1.0;
    letter-spacing: -0.03em;
    color: #f0ebe0;
    margin: 0 0 1rem;
}
.hero h1 span {
    color: #ff8c32;
}
.hero-sub {
    font-size: 1.05rem;
    font-weight: 300;
    color: #a09890;
    max-width: 520px;
    margin: 0 auto !important;
    line-height: 1.65;
}

/* ── Divider ── */
.divider {
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(255,140,50,0.3), transparent);
    margin: 2rem 0;
}

/* ── Input card ── */
.st-key-input_card {
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,140,50,0.15);
    border-radius: 16px;
    padding: 1.5rem 1.8rem;
    margin-bottom: 0.5rem;
    backdrop-filter: blur(8px);
}

/* ── Streamlit input overrides ── */
.stTextInput > div > div > input {
    background: rgba(255,255,255,0.05) !important;
    border: 1px solid rgba(255,140,50,0.25) !important;
    border-radius: 10px !important;
    color: #f0ebe0 !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 1rem !important;
    padding: 0.75rem 1rem !important;
    transition: border-color 0.2s, box-shadow 0.2s !important;
}
.stTextInput > div > div > input:focus {
    border-color: #ff8c32 !important;
    box-shadow: 0 0 0 3px rgba(255,140,50,0.12) !important;
}
.stTextInput > label {
    font-family: 'DM Mono', monospace !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.15em !important;
    text-transform: uppercase !important;
    color: #ff8c32 !important;
    font-weight: 500 !important;
}

/* ── Button ── */
.stButton > button {
    background: linear-gradient(135deg, #ff8c32 0%, #ff5a1a 100%) !important;
    color: #0a0a0f !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    letter-spacing: 0.04em !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.7rem 2.2rem !important;
    cursor: pointer !important;
    transition: transform 0.15s, box-shadow 0.15s, opacity 0.15s !important;
    box-shadow: 0 4px 20px rgba(255,140,50,0.3) !important;
    width: 100%;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 28px rgba(255,140,50,0.4) !important;
    opacity: 0.95 !important;
}
.stButton > button:active {
    transform: translateY(0) !important;
}
.stButton > button:disabled {
    opacity: 0.45 !important;
    transform: none !important;
    box-shadow: none !important;
    cursor: default !important;
}
.st-key-examples .stButton > button {
    background: rgba(255,255,255,0.05) !important;
    border: 1px solid rgba(255,255,255,0.16) !important;
    border-radius: 6px !important;
    color: #cdc8bf !important;
    font-weight: 400 !important;
    padding: 0.25rem 0.8rem !important;
    box-shadow: none !important;
}
.st-key-examples .stButton > button:hover { border-color: #ff8c32 !important; }

/* ── Pipeline step cards ── */
.step-card {
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 14px;
    padding: 1.5rem 1.8rem;
    margin-bottom: 1.2rem;
    position: relative;
    overflow: hidden;
    transition: border-color 0.3s;
}
.step-card.active {
    border-color: rgba(255,140,50,0.4);
    background: rgba(255,140,50,0.04);
}
.step-card.done {
    border-color: rgba(80,200,120,0.3);
    background: rgba(80,200,120,0.03);
}
.step-card::before {
    content: '';
    position: absolute;
    left: 0; top: 0; bottom: 0;
    width: 3px;
    border-radius: 14px 0 0 14px;
    background: rgba(255,255,255,0.05);
    transition: background 0.3s;
}
.step-card.active::before { background: #ff8c32; }
.step-card.done::before   { background: #50c878; }

.step-header {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    margin-bottom: 0.3rem;
}
.step-num {
    font-family: 'DM Mono', monospace;
    font-size: 0.68rem;
    font-weight: 500;
    letter-spacing: 0.15em;
    color: #ff8c32;
    opacity: 0.7;
}
.step-title {
    font-family: 'Syne', sans-serif;
    font-size: 0.95rem;
    font-weight: 700;
    color: #f0ebe0;
}
.step-status {
    margin-left: auto;
    font-family: 'DM Mono', monospace;
    font-size: 0.68rem;
    letter-spacing: 0.1em;
}
.status-waiting  { color: #9a938a; }
.status-running  { color: #ff8c32; }
.status-done     { color: #50c878; }
.status-failed   { color: #ff7b6b; }

/* ── Report & feedback panels ── */
.st-key-report_panel, .st-key-feedback_panel, .st-key-live_panel {
    background: rgba(255,255,255,0.025);
    border: 1px solid rgba(255,140,50,0.2);
    border-radius: 16px;
    padding: 1.8rem 2rem;
    margin-top: 1rem;
}
.st-key-feedback_panel { border-color: rgba(80,200,120,0.2); }
.st-key-live_panel:not(:has([data-testid="stMarkdownContainer"])) { display: none; }
.st-key-report_panel h1, .st-key-live_panel h1 { font-size: 1.7rem !important; }
.st-key-report_panel h2, .st-key-live_panel h2 { font-size: 1.3rem !important; }
.st-key-report_panel h3, .st-key-live_panel h3 { font-size: 1.08rem !important; }
.panel-label {
    font-family: 'DM Mono', monospace;
    font-size: 0.7rem;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    padding-bottom: 0.7rem;
}
.panel-label.orange {
    color: #ff8c32;
    border-bottom: 1px solid rgba(255,140,50,0.15);
}
.panel-label.green {
    color: #50c878;
    border-bottom: 1px solid rgba(80,200,120,0.15);
}
.score {
    display: inline-block;
    border: 1px solid rgba(80,200,120,0.4);
    border-radius: 999px;
    padding: 0.2rem 0.9rem;
    color: #50c878;
    font-size: 0.85rem;
}

/* ── Phones ── */
@media (max-width: 640px) {
    .block-container { padding: 1rem 1rem 3rem; }
    .hero { padding: 2rem 0 1rem; }
    .st-key-input_card, .st-key-report_panel, .st-key-feedback_panel, .st-key-live_panel { padding: 1.1rem; }
}

/* ── Progress text ── */
.stSpinner > div { color: #ff8c32 !important; }

/* ── Expander ── */
details summary {
    font-family: 'DM Mono', monospace !important;
    font-size: 0.75rem !important;
    color: #a09890 !important;
    letter-spacing: 0.1em !important;
    cursor: pointer;
}

/* ── Section heading ── */
.section-heading {
    font-family: 'Syne', sans-serif;
    font-size: 1.3rem;
    font-weight: 700;
    color: #f0ebe0;
    margin: 2rem 0 1rem;
}

/* ── Toast-style notice ── */
.notice {
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    color: #9a938a;
    text-align: center;
    margin-top: 3rem;
    letter-spacing: 0.08em;
}
</style>
""", unsafe_allow_html=True)


# ── Helper: render a step card ────────────────────────────────────────────────
def step_card(num: str, title: str, state: str, desc: str = ""):
    status_map = {
        "waiting": ("WAITING", "status-waiting"),
        "running": ("● RUNNING", "status-running"),
        "done":    ("✓ DONE",   "status-done"),
        "failed":  ("✕ FAILED", "status-failed"),
    }
    label, cls = status_map.get(state, ("", ""))
    card_cls = {"running": "active", "done": "done"}.get(state, "")
    st.markdown(f"""
    <div class="step-card {card_cls}">
        <div class="step-header">
            <span class="step-num">{num}</span>
            <span class="step-title">{title}</span>
            <span class="step-status {cls}">{label}</span>
        </div>
        {"<div style='font-size:0.82rem;color:#a09890;margin-top:0.3rem;'>"+desc+"</div>" if desc else ""}
    </div>
    """, unsafe_allow_html=True)


# ── Helper: download button ───────────────────────────────────────────────────
def download_report(report: str, file_name: str):
    """Build the file in the browser. st.download_button fetches it from the server,
    which fails on Vercel when the request reaches another instance of the app."""
    data = base64.b64encode(report.encode("utf-8")).decode("ascii")
    pdf_data = base64.b64encode(report_pdf(report)).decode("ascii")
    pdf_name = file_name.removesuffix(".md") + ".pdf"
    st.iframe(f"""
    <style>
        body {{ margin: 0; }}
        a {{ display: inline-block; padding: 0.5rem 0.9rem; border: 1px solid rgba(255,140,50,0.4);
            border-radius: 10px; color: #f0ebe0; font: 0.9rem sans-serif; text-decoration: none; }}
        a:hover, a:focus-visible {{ border-color: #ff8c32; color: #ff8c32; }}
    </style>
    <a download="{escape(file_name, quote=True)}" href="data:text/markdown;charset=utf-8;base64,{data}">Download Markdown</a>
    <a download="{escape(pdf_name, quote=True)}" href="data:application/pdf;base64,{pdf_data}">Download PDF</a>
    """, height=48)


# ── Session state init ────────────────────────────────────────────────────────
for key, value in {"results": {}, "history": [], "running": False, "error": "", "failed_step": "", "topic": "", "unlocked": False}.items():
    st.session_state.setdefault(key, value)


# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
    <div class="hero-eyebrow">Multi-Agent AI System</div>
    <h1>Research<span>Mind</span></h1>
    <p class="hero-sub">
        Four specialized AI agents collaborate — searching, reading, writing,
        and critiquing — to deliver a polished research report on any topic.
    </p>
</div>
<div class="divider"></div>
""", unsafe_allow_html=True)


# ── Access code ───────────────────────────────────────────────────────────────
access_code = os.getenv("ACCESS_CODE", "").strip()

if access_code and not st.session_state.unlocked:
    with st.form("access"):
        entered = st.text_input("Access Code", type="password")
        if st.form_submit_button("Continue"):
            if hmac.compare_digest(entered.strip().encode(), access_code.encode()):
                st.session_state.unlocked = True
                st.rerun()
            time.sleep(1)   # slows down guessing
            st.error("That code is not right.")
    st.stop()


# ── Actions ───────────────────────────────────────────────────────────────────
def start_research(topic: str | None = None):
    if topic:
        st.session_state.topic_input = topic
    st.session_state.topic = st.session_state.topic_input.strip()
    st.session_state.results = {}
    st.session_state.error = st.session_state.failed_step = ""
    if not st.session_state.topic:
        st.session_state.error = "Please enter a research topic first."
    elif missing_keys := [
        " or ".join(names)
        for names in (("OPENAI_API_KEY", "ANTHROPIC_API_KEY"), ("TAVILY_API_KEY",))
        if not any(os.getenv(name) for name in names)
    ]:
        st.session_state.error = f"Research is not available yet. Missing settings: {', '.join(missing_keys)}."
    else:
        try:
            research_provider()
        except ModelConfigurationError as error:
            st.session_state.error = f"Research is not available yet. {error}"
        else:
            st.session_state.running = True


def retry_research():
    st.session_state.error = st.session_state.failed_step = ""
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


# ── Layout: input left, pipeline right ───────────────────────────────────────
running = st.session_state.running
col_input, col_spacer, col_pipeline = st.columns([5, 0.5, 4])

with col_input:
    with st.container(key="input_card"):
        st.text_input(
            "Research Topic",
            placeholder="e.g. Recent quantum computing breakthroughs",
            key="topic_input",
            max_chars=300,
            disabled=running,
        )
        st.button(
            "Researching…" if running else "⚡  Run Research Pipeline",
            on_click=start_research, disabled=running, width="stretch",
        )

    with st.container(key="examples", horizontal=True, vertical_alignment="center"):
        st.markdown(":small[Or try:]", width="content")
        for example in ("AI agents at work", "CRISPR gene editing", "Fusion energy progress"):
            st.button(example, on_click=start_research, args=(example,), disabled=running)

with col_pipeline:
    st.markdown('<div class="section-heading">Pipeline</div>', unsafe_allow_html=True)
    cards = {step: st.empty() for step in STEPS}


def show_card(step: str, status: str):
    title, description = STEPS[step]
    with cards[step]:
        step_card(f"{list(STEPS).index(step) + 1:02}", title, status, description)


results = st.session_state.results
for step in STEPS:
    if step == "plan" and "search" in results and "plan" not in results:
        continue
    if step == st.session_state.failed_step:
        show_card(step, "failed")
    else:
        show_card(step, "done" if step in results else "waiting")


# ── Run pipeline ──────────────────────────────────────────────────────────────
if running:
    st.info("This usually takes 2 to 3 minutes. Keep this page open.")
    with st.container(key="live_panel"):
        live = st.empty()
    current, last_update = None, 0.0
    with get_usage_metadata_callback() as usage:
        try:
            for step, status, text in run_research(st.session_state.topic, results):
                if status == "text":
                    if step in ("draft", "report") and time.monotonic() - last_update > 0.3:
                        live.markdown(text)
                        last_update = time.monotonic()
                    continue
                show_card(step, status)
                current = step
        except Exception as e:
            traceback.print_exc()   # details go to the server log, not the page
            st.session_state.failed_step = current or ""
            st.session_state.error = explain_error(e)
        else:
            remember_report()
    if usage.usage_metadata:
        totals = results.setdefault("token_usage", {"input_tokens": 0, "output_tokens": 0})
        results.setdefault("reported_models", set()).update(usage.usage_metadata)
        for model_usage in usage.usage_metadata.values():
            for token_type in totals:
                totals[token_type] += model_usage.get(token_type, 0)
    st.session_state.running = False
    st.rerun()


# ── Errors ────────────────────────────────────────────────────────────────────
if st.session_state.error:
    st.error(st.session_state.error)
    if st.session_state.topic and not st.session_state.error.startswith("Research is not available"):
        st.button("Try again", on_click=retry_research, help="Carries on from the step that failed")


# ── Results display ───────────────────────────────────────────────────────────
report = results.get("report") or results.get("draft")

if totals := results.get("token_usage"):
    with st.expander("Model usage"):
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
        st.caption("Usage includes tokens reported by the model provider. Estimates exclude search charges and billing adjustments.")

if report:
    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    if "report" in results and (score := score_of(results["critic"])):
        st.markdown(f'<span class="score">Critic scored the draft {score}, then it was revised</span>',
                    unsafe_allow_html=True)

    with st.container(key="report_panel"):
        label = "Final Research Report" if "report" in results else "Draft Report (not revised yet)"
        st.markdown(f'<div class="panel-label orange">📝 {label}</div>', unsafe_allow_html=True)
        st.markdown(report)
        download_report(report, report_file_name(st.session_state.topic))

    if "critic" in results:
        with st.container(key="feedback_panel"):
            st.markdown('<div class="panel-label green">🧐 Critic Feedback on the Draft</div>', unsafe_allow_html=True)
            st.markdown(results["critic"])

if "search" in results:
    with st.expander("🔍 Search summary"):
        st.markdown(results["search"])
        for query in results.get("plan", []):
            st.text(query)

if "reader" in results:
    with st.expander(f"📄 Pages read ({len(results['pages'])})"):
        st.markdown(results["reader"])
        for page in results["pages"]:
            st.text(f"{page['url']}\n\n{page['text'][:2000]}")

with st.expander("Research history"):
    st.caption("The last 10 completed reports stay available while this browser session is connected.")
    history = st.session_state.history
    if history:
        if st.button("Clear history"):
            history.clear()
            st.session_state.pop("history_selection", None)
            st.rerun()
        selection = st.selectbox(
            "Completed report",
            range(len(history)),
            format_func=lambda index: f"{history[index]['topic']} · {history[index]['finished']}",
            index=None,
            key="history_selection",
        )
        if selection is not None:
            saved = history[selection]
            st.markdown(saved["report"])
            download_report(saved["report"], report_file_name(saved["topic"]))
    else:
        st.write("Completed reports will appear here.")


# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="notice">
    ResearchMind · Powered by LangChain multi-agent pipeline · Built with Streamlit
</div>
""", unsafe_allow_html=True)
