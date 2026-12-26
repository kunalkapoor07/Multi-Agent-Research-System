# ResearchMind — Multi-Agent Research System

Four specialized AI agents/chains built on **LangChain** with **OpenAI or Claude** collaborate to research any topic end-to-end: searching the web, reading the best sources, drafting a structured report, critiquing it, and revising it from the critique. Comes with both a **Streamlit web UI** and a **CLI pipeline**.

## Pipeline

| Step | Component | Role |
|---|---|---|
| 1 | **Search Agent** (`agents.py`) | Uses the `web_search` tool (Tavily) to gather recent, reliable info on the topic |
| 2 | **Reader Agent** (`agents.py`) | Uses the `scrape_url` tool to read the 2 or 3 most relevant pages |
| 3 | **Writer Chain** (`agents.py`) | Drafts a structured report: Introduction, Key Findings, Conclusion, Sources |
| 4 | **Critic Chain** (`agents.py`) | Scores the report (X/10), lists strengths, areas to improve, and a verdict |
| 5 | **Final Revision** (`agents.py`) | Rewrites the draft from the critic's feedback |

## Project Structure

```
Multi-agent-research-system-main/
├── agents.py          # Agent builders (search, reader) + writer/critic/revision LLM chains
├── tools.py            # web_search (Tavily) and scrape_url (BeautifulSoup) tools
├── pipeline.py          # The 5-step pipeline, shared by the web UI and the CLI
├── app.py             # Streamlit UI — same pipeline with a styled dashboard
├── requirements.txt        # Python dependencies
└── .gitignore           # Ignores .env
```

## Requirements

- Python 3.10+
- OpenAI API key or Anthropic API key
- Tavily API key ([tavily.com](https://tavily.com))

## Setup

1. **Clone / extract the project**

2. **Create a virtual environment (recommended)**
   ```bash
   python -m venv venv
   source venv/bin/activate      # Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Add your API keys**

   Create a `.env` file in the project root:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here   # or ANTHROPIC_API_KEY=...
   TAVILY_API_KEY=your_tavily_api_key_here
   ```

## Usage

### Option A — CLI

```bash
python pipeline.py "Recent quantum computing breakthroughs" --out report.md
```
Prints the final report and the critic's review of the draft. Without a topic it asks for one, and without `--out` nothing is saved.

### Option B — Web UI (Streamlit)

```bash
streamlit run app.py
```
Opens a browser dashboard where you can:
- Enter a research topic or pick an example
- Watch each pipeline step (Search → Reader → Writer → Critic → Revision) update live, with the report appearing as it is written
- Carry on from the step that failed with **Try again**
- Read the final report rendered as Markdown
- Download the report as a `.md` file
- View the search summary and the pages that were read in collapsible panels

## Deploy to Vercel

`asgi.py` serves the Streamlit app on Vercel. In the Vercel project, set **Root Directory** to `Multi-agent-research-system-main` and add `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`, and `TAVILY_API_KEY` under **Environment Variables**.

Add `ACCESS_CODE` too, unless anyone with the link may run research on your API credits. Visitors then have to enter that code first. Without it the site is open to everyone. A new or changed variable takes effect after a redeploy.

On the Hobby plan a connection lasts at most 5 minutes. After that the page reconnects and may lose the current report, so download it when it is ready.

## Notes

- Default LLM: `gpt-4o-mini` when `OPENAI_API_KEY` is set, otherwise `claude-opus-5-6` (set `ANTHROPIC_MODEL` to use another Claude model)
- `scrape_url` keeps the first 15,000 characters of a page, and refuses addresses on private networks
- If the web search fails or finds nothing, the run stops instead of writing a report without sources
- Make sure `.env` is present locally — it's excluded from version control via `.gitignore`

## Tech Stack

LangChain · LangChain-OpenAI · OpenAI API · Tavily Search · BeautifulSoup4 · Streamlit · Pydantic · Rich · Tenacity
