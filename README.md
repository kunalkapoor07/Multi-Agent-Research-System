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

A run usually takes 2 to 3 minutes. The time and tokens it used are shown with the report.

## Check the claims

The **Claims** tab puts each statement beside the passage it cites, marks the words they share, and gives one of seven labels: wording found, partly found, may say the opposite, figure not on page, wording not found, page not read, or no source. The tab opens on the statements that need a look. The final revision also receives this list and is asked to correct, cite or remove those statements.

The comparison only matches words and figures. This is what it did on [SciFact](https://github.com/allenai/scifact), a public set of claims that scientists checked against research abstracts:

| The abstract | "Wording found" | "May say the opposite" |
|---|---:|---:|
| Supports the claim | 67 of 138 | 0 |
| Contradicts it | 13 of 71 | 9 |
| Says neither | 9 of 131 | 2 |

So "Wording found" is a good sign but not proof, and most contradictions end up under "Partly found". The passage it shows holds a sentence the scientists chose in 99 of 209 cases. Use it to find the place, and then read the page. The [example report](https://researchmind-gilt.vercel.app) includes a wrong figure to find.

## Features

- **Edit the searches.** Tick a box to see the planned searches and change them before they run.
- **Live progress and retry.** Step cards update as the agents work. After a failure, a run carries on from the step that failed.
- **Report workspace.** See the claims, evidence, draft review, tokens and time taken beside the report.
- **History and exports.** Keep up to ten reports in the browser session. Download Markdown, PDF or a JSON archive.
- **Resumable command line.** Save progress to a local checkpoint and carry on later.
- **OpenAI or Claude**, with an optional access code to protect your credits.
- **Example report** that needs no keys.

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

## Evaluation

| Check | Needs keys | Status |
|---|---|---|
| [Passage ranking](docs/retrieval-evaluation.md), 8 cases | No | 8 of 8 ranked first |
| [Citation records](docs/citation-evaluation.md), 5 cases | No | 5 of 5 correct |
| Real claims from SciFact: `python -m evaluation.scifact` | No | Right paper first among 5,183 for 136 of 188 claims, and in the first four for 163. Plain BM25 gets 135 and 161 |
| Claim comparison, 20 cases: `python -m evaluation.score_claims` | No | "Wording found" for 6 of 10 supported statements and 4 of 10 others |
| Pipeline against one model call, 20 questions: `python -m evaluation.compare` | Yes | Not run yet |

SciFact is independent of this project. It downloads 3 MB, takes about two minutes, and shows that the passage ranking is about as good as standard BM25, not better. The other offline cases were written for this project, so they only guard against changes. The last check opens every page that either method cites, then compares the facts mentioned, checked statements, time and tokens. It uses paid services, so start with `--limit 2`.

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
| `app.py`, `workspace.css` | Web app |
| `pipeline.py` | Research stages, retry and the command line |
| `agents.py`, `tools.py`, `reader_guard.py` | The model, prompts, web search and page reading |
| `retrieval.py`, `citations.py`, `claims.py` | Passage ranking, citation records and the claim comparison |
| `checkpoint.py`, `history_archive.py`, `report_export.py` | Saving, restoring and exporting |
| `fonts/` | Liberation Sans and DejaVu fonts for the PDF, with their licences |
| `evaluation/` | Questions, labelled statements and the scripts that score them |

## Limits

- Reports and critic feedback are AI-generated and can be wrong. Check important facts in the linked sources; neither the critic nor the lexical citation review is an independent factual-verification benchmark.
- Report history lives only in the active browser session unless you download a JSON archive. Restoring sends the file into the app session; there is no shared server-side history database. Only restore trusted files to trusted deployments.
- The PDF's bundled fonts cover Latin, Greek, Cyrillic and common symbols. Hindi, Chinese, Japanese and emoji do not print correctly; download Markdown for those reports.
- On Vercel's Hobby plan a connection lasts at most 5 minutes. After that the page reconnects and may lose the current report.
- The reader keeps the first 15,000 characters of a page and refuses addresses on private networks.
- Search snippets are bounded and flattened; the reader cannot request an unlisted URL directly. Public redirects are still allowed and validated at each hop, and repeated reads use an in-memory run cache.
- Retrieval is lexical, not semantic or factual verification. Unrelated passages may share vocabulary, and paraphrases without common terms can be missed.

## Built with

[LangChain](https://www.langchain.com) · [Streamlit](https://streamlit.io) · [Tavily](https://tavily.com) · [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) · OpenAI or Claude
