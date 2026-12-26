<div align="center">

# ResearchMind

**Give it a topic. AI agents search the web, read the best pages, write a report, review it and improve it.**

[![Live demo](https://img.shields.io/badge/Live_demo-researchmind-ff8c32)](https://researchmind-gilt.vercel.app)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69-FF4B4B?logo=streamlit&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1.x-1C3C3C?logo=langchain&logoColor=white)

[Live demo](https://researchmind-gilt.vercel.app) · [How it works](#how-it-works) · [Run it](#run-it) · [Deploy](#deploy-to-vercel)

</div>

| Pick a topic | Watch each step live | Read the finished report |
|---|---|---|
| ![Start page with a topic box and example topics](docs/img/start.png) | ![Step cards while the report is being written](docs/img/running.png) | ![Finished report with the critic's score](docs/img/report.png) |

## How it works

```mermaid
flowchart LR
    T([Topic]) --> S[Search Agent] --> R[Reader Agent] --> W[Writer Chain] --> C[Critic Chain] --> F[Final Revision] --> O([Report])
    S -.- Tavily[(Tavily search)]
    R -.- Web[(Web pages)]
```

| Step | What it does |
|---|---|
| **1. Search Agent** | Finds recent, reliable information with Tavily |
| **2. Reader Agent** | Opens the 2 or 3 most relevant pages and takes notes |
| **3. Writer Chain** | Drafts a structured report with sources |
| **4. Critic Chain** | Scores the draft out of 10 and lists what to improve |
| **5. Final Revision** | Rewrites the draft from the critic's feedback |

A run usually takes 2 to 3 minutes.

## Features

- **Live progress.** The step cards update as the agents work, and the report appears while it is written.
- **No report without sources.** If the web search fails or finds nothing, the run stops.
- **Try again.** After a failure, a run carries on from the step that failed.
- **Download.** Save the report as a Markdown file.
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

This prints the final report and the critic's review of the draft. Without a topic it asks for one, and without `--out` nothing is saved.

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

The dashboard shows provider-reported input and output tokens for the current research run. Cost estimates use the configured rates and omit Tavily fees, cache discounts, and other provider billing adjustments.

## Deploy to Vercel

1. Import this repository in Vercel and leave **Root Directory** empty.
2. Add the settings above under **Environment Variables**.
3. Deploy. `asgi.py` serves the Streamlit app.

Without `ACCESS_CODE`, anyone with the link can run research on your API credits. A new or changed variable takes effect after a redeploy.

## Find your way

| File | What is in it |
|---|---|
| `app.py` | Web app |
| `pipeline.py` | The five steps, and the command line |
| `agents.py` | The model, the agents and their prompts |
| `tools.py` | Web search and page reading |
| `asgi.py` | Entry point for Vercel |
| `.streamlit/config.toml` | Dark theme |
| `docs/img/` | Screenshots for this page |

## Limits

- Reports are written by AI and can be wrong. Check important facts in the linked sources.
- Reports are not saved. Download yours before you close the page.
- On Vercel's Hobby plan a connection lasts at most 5 minutes. After that the page reconnects and may lose the current report.
- The reader keeps the first 15,000 characters of a page and refuses addresses on private networks.

## Built with

[LangChain](https://www.langchain.com) · [Streamlit](https://streamlit.io) · [Tavily](https://tavily.com) · [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) · OpenAI or Claude
