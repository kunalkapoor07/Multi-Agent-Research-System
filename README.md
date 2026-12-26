<div align="center">

# ResearchMind

**Turn a research question into a sourced report. ResearchMind plans web searches, gathers evidence, and revises its report after a critique.**

[![Live demo](https://img.shields.io/badge/Live_demo-researchmind-ff8c32)](https://researchmind-gilt.vercel.app)
[![CI](https://github.com/kunalkapoor07/Multi-Agent-Research-System/actions/workflows/ci.yml/badge.svg)](https://github.com/kunalkapoor07/Multi-Agent-Research-System/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69-FF4B4B?logo=streamlit&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1.x-1C3C3C?logo=langchain&logoColor=white)

[Live demo](https://researchmind-gilt.vercel.app) · [How it works](#how-it-works) · [Run locally](#run-it) · [Releases and video](https://github.com/kunalkapoor07/Multi-Agent-Research-System/releases) · [Contribute](CONTRIBUTING.md)

</div>

| Start a research run | Explore a sample report |
|---|---|
| ![Research workspace with a question field and a live progress panel](docs/img/workspace.png) | ![An example report with evidence and draft review tabs, plus download controls](docs/img/workspace-example.png) |

The example report uses fictional research data.

## How it works

```mermaid
flowchart LR
    T([Topic]) --> P[Research Plan] --> S[Web Search] --> R[Reader Agent] --> W[Writer Chain] --> C[Critic Chain] --> F[Final Revision] --> O([Report])
    S -.- Tavily[(Tavily search)]
    R -.- Web[(Web pages)]
```

| Step | What it does |
|---|---|
| **1. Research Plan** | Breaks the topic into up to three distinct search queries |
| **2. Web Search** | Sends the queries to Tavily concurrently and shows the plan and result count in the search summary |
| **3. Reader Agent** | Chooses relevant pages from the search results and takes notes; a run-scoped tool permits at most five network reads |
| **4. Writer Chain** | Drafts a structured report from hybrid lexical-ranked passages and their original source URLs |
| **5. Critic Chain** | Reviews the draft against gathered evidence, identifying claims needing support and possible contradictions |
| **6. Final Revision** | Rewrites the draft and checks which citation links match pages the reader opened |

A run usually takes 2 to 3 minutes.

## Features

- **Live progress.** The step cards update as the agents work, and the report appears while it is written.
- **Interactive example.** Open **Example report** to explore a fictional research run, inspect its evidence, and download the report without credentials or provider calls.
- **Report workspace.** Use the evidence, draft review, and model usage views to inspect a run without interrupting the report.
- **Partial search results.** The run can continue when at least one planned search returns sources. The search summary shows failed queries as a count.
- **Try again.** After a failure, a run carries on from the step that failed. A failed search step reuses the query plan and any completed searches when it can.
- **History and exports.** Reopen up to ten reports in the current browser session. Download them as Markdown or as a text PDF with a clickable source index. Export a JSON report archive and restore it in another trusted app session without calling model providers.
- **Hybrid lexical retrieval.** Combines term-frequency saturation, inverse document frequency, spelling/inflection character trigrams, and adjacent phrase matching without model or embedding-service calls. See the [offline retrieval evaluation](docs/retrieval-evaluation.md) for measured regression cases and limitations.
- **Citation checks.** See which citation URLs were confirmed by the reader and inspect excerpts for distinct claim contexts, even when a source is cited more than once. This is provenance, not proof of factual correctness.
- **Resumable CLI checkpoints.** Save local progress after completed stages, reopen a run after an interruption, and export a completed checkpoint without API credentials.
- **OpenAI or Claude.** Use whichever API key you have.
- **Optional access code.** Keep strangers from spending your API credits.
- **Web app and command line.** Both use the same pipeline.

## Run it

You need Python 3.11 or newer, a [Tavily](https://tavily.com) API key, and an [OpenAI](https://platform.openai.com) or [Anthropic](https://platform.claude.com) API key.

```bash
git clone https://github.com/kunalkapoor07/Multi-Agent-Research-System.git
cd Multi-Agent-Research-System

python -m venv venv
venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell, run the following after cloning and entering the repository.

```powershell
py -3 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Add your keys to `.env`. The examples below use an activated environment. Run `source venv/bin/activate` on macOS or Linux, or `.\venv\Scripts\Activate.ps1` in PowerShell. You can also use the environment’s Python directly with `-m streamlit run app.py` or `pipeline.py`.

**Web app**

```bash
streamlit run app.py
```

**Command line**

```bash
python pipeline.py "Recent quantum computing breakthroughs" --out report.md
```

This prints the final report and the critic's review of the draft. Without a topic it asks for one. To resume across terminal sessions, explicitly opt in to a local checkpoint:

```bash
python pipeline.py "Recent quantum computing breakthroughs" --checkpoint research.checkpoint.json --out report.md
```

Repeat the same command after an interruption, using the same topic and path. The checkpoint is atomically saved after complete stages and following handled failures; a hard stop mid-stage may require repeating that stage. A completed checkpoint can export its report without calling providers. Checkpoints contain research topics, retrieved page text and drafts—not provider credentials. Keep them private, do not use checkpoints from untrusted sources, and delete them when no longer needed. Without `--out` or `--checkpoint`, nothing is saved.

## Settings

Put these in `.env` locally, or under **Environment Variables** on Vercel. Never commit `.env`.

| Variable | Needed | What it is for |
|---|---|---|
| `TAVILY_API_KEY` | Yes | Web search |
| `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | One of them | The AI model. OpenAI is used when both are set |
| `ANTHROPIC_MODEL` | No | Another Claude model. The default is `claude-opus-5-6` |
| `OPENAI_MODEL` | No | Another OpenAI model. The default is `gpt-4o-mini` |
| `RESEARCH_PROVIDER` | No | Choose `openai` or `anthropic` for this deployment. The selected provider needs its own API key |
| `RESEARCH_INPUT_USD_PER_MILLION` and `RESEARCH_OUTPUT_USD_PER_MILLION` | No | Set both to estimate model costs in the dashboard |
| `ACCESS_CODE` | No | Visitors must enter this code before they can run research |

The dashboard shows provider-reported input and output tokens and model names for the current research run. If one model reports usage, the cost estimate uses the configured rates and omits Tavily fees, cache discounts, and other billing adjustments. If several models report usage, token totals remain visible and the estimate is withheld.

## Deploy to Vercel

1. Import this repository in Vercel and leave **Root Directory** empty.
2. Add the settings above under **Environment Variables**.
3. Deploy. `asgi.py` serves the Streamlit app.

Without `ACCESS_CODE`, anyone with the link can run research on your API credits. A new or changed variable takes effect after a redeploy.

## Find your way

| File | What is in it |
|---|---|
| `app.py` | Web app |
| `pipeline.py` | Research stages, retry state and the command line |
| `checkpoint.py` | Local JSON checkpoint validation and atomic persistence |
| `history_archive.py` | Bounded JSON completed-report archive validation and duplicate-safe restoration |
| `retrieval.py` | Deterministic hybrid lexical passage ranking |
| `agents.py` | The model, the agents and their prompts |
| `tools.py` | Web search and page reading |
| `asgi.py` | Entry point for Vercel |
| `.streamlit/config.toml` | Dark theme |
| `docs/img/` | Screenshots for this page |

## Limits

- Reports and critic feedback are AI-generated and can be wrong. Check important facts in the linked sources; neither the critic nor the lexical citation review is an independent factual-verification benchmark.
- Report history lives only in the active browser session unless you download a JSON archive. Restoring sends the file into the app session; there is no shared server-side history database. Only restore trusted files to trusted deployments.
- The PDF's built-in fonts cover a limited range of characters. Download Markdown to preserve the complete Unicode text.
- On Vercel's Hobby plan a connection lasts at most 5 minutes. After that the page reconnects and may lose the current report.
- The reader keeps the first 15,000 characters of a page and refuses addresses on private networks.
- Search snippets are bounded and flattened; the reader cannot request an unlisted URL directly. Public redirects are still allowed and validated at each hop, and repeated reads use an in-memory run cache.
- Retrieval is lexical, not semantic or factual verification. Unrelated passages may share vocabulary, and paraphrases without common terms can be missed.

## Built with

[LangChain](https://www.langchain.com) · [Streamlit](https://streamlit.io) · [Tavily](https://tavily.com) · [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) · OpenAI or Claude
