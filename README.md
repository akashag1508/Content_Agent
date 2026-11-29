# Content Agent

**An AI agent that researches what is trending on the web for any topic, ranks the top 10 content ideas with real sources, and drafts an article from the one you pick.**

Two agents work in sequence, with a person choosing in between:

1. **Research agent.** GPT-4o (Azure OpenAI) decides what to search, runs live DuckDuckGo searches through tool calling, cross-checks what it finds, and returns 10 ranked ideas. Each idea comes with a content type, trend strength, audience, angle, keywords and one source URL taken from the search results.
2. **Writer agent.** You pick an idea and edit the writing instructions (tone, length, format). The agent turns the idea brief into a Markdown draft that is ready to paste.

It runs as a Streamlit web app or as a command-line script.

---

## Why I built it

Most of the time spent on creator content goes into the step before writing: finding out what people care about this week and which angle is not already covered. Asking a chatbot gives generic ideas from its training data. This agent is told to search before it suggests anything, cite one real URL per idea, and stay inside a hard budget for both searches and dollars.

## How it works

```mermaid
flowchart LR
    U[You: topics] --> R{Research agent<br/>GPT-4o}
    R -- tool call: web_search --> S[DuckDuckGo]
    S -- titles, URLs, snippets --> R
    R -- budget left? --> R
    R --> P[Parser:<br/>10 idea cards]
    P --> H[You: pick an idea,<br/>edit instructions]
    H --> W[Writer agent<br/>GPT-4o]
    W --> D[Markdown draft:<br/>copy or download]
```

**The research loop** ([agent.py](agent.py), `run_agent` in [app.py](app.py))

- The system prompt ([master_prompt.py](master_prompt.py)) sets a five-step method: trend discovery, audience intent, competitor content, gap analysis, then checking each trend against at least 3 searches.
- The model gets one tool, `web_search(query)`. It chooses the queries and often runs several in parallel in one round.
- Each round's results go back to the model until it writes the report in a fixed format.
- Today's date is passed in, so the agent searches for this year's trends and not the year in its training data.

**Guardrails in code, not only in the prompt**

| Guardrail | How it works |
|---|---|
| Search budget | Maximum number of search rounds per run (CLI: 10, app slider: 3 to 20, default 5) |
| Cost cap | Token use is priced after every call; the run stops at the cap (default $0.50) |
| No lost work | When either budget runs out, the agent writes the final report from the research it already has instead of returning nothing |
| Grounded sources | The prompt requires a real URL from the search results for every idea; the UI links straight to it |
| Confirm before spending | The CLI shows topics, model and limits, and asks before it starts |
| Clear errors | Wrong deployment, bad key and connection failures each give a specific fix |

**The writer** ([article_writer_prompt.py](article_writer_prompt.py)) makes a single call with the idea brief and your instructions. It returns Markdown only, with no preamble, so the draft can go straight into a CMS.

## Verified results

Tested end to end on 29 Nov 2026 with live Azure OpenAI (GPT-4o) and live DuckDuckGo search:

| Check | Result |
|---|---|
| Research run, topic "AI agents for product managers" | 9 live searches, 10 ideas, trend summary, about 22 seconds, about $0.05 |
| Run stopped at the budget (1 search round) | Full report still produced from 6 searches, about $0.05 |
| Parser on real model output | 10 of 10 ideas with all 7 fields filled |
| Writer agent | Clean Markdown draft of the requested length, H1 headline first |
| Streamlit UI (headless `AppTest`) | All 4 pages load with no errors; 10 cards, 20 badges, 10 source links; "Write Article" passes the full brief to the writer page |
| Unit tests | 6 of 6 pass (`python -m unittest discover tests`) |

Fixes made during this review: the parser was dropping every field except the title when the model wrote `**Field:**` instead of `**Field**:`; a run that hit its budget threw away all its research; and the prompt was hard-coded to 2025.

## Quick start

Requires Python 3.10 or later and an Azure OpenAI deployment (GPT-4o or similar).

```bash
git clone https://github.com/akashag1508/Content_Agent.git
cd Content_Agent
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then add your Azure values
```

**Web app**

```bash
streamlit run app.py
```

Open http://localhost:8501. You can also enter your Azure details on the **Settings** page, which saves them to your local `.env` and has a **Test Connection** button.

**Command line**

```bash
python agent.py
```

Enter one topic per line, press Enter on an empty line, confirm, and the report prints and saves as `content_ideas_<timestamp>.md`.

**Tests**

```bash
python -m unittest discover tests
```

## Configuration

| Variable | Required | Example |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` | Yes | `https://your-resource.openai.azure.com/` |
| `AZURE_OPENAI_KEY` | Yes | Key 1 from the Azure portal |
| `AZURE_OPENAI_DEPLOYMENT` | Yes | Your deployment name, for example `gpt-4o` |
| `AZURE_OPENAI_API_VERSION` | No | `2024-12-01-preview` (default) |
| `MAX_COST_USD` | No | `0.50` (default cost cap per run) |

`.env` is git-ignored. Keys stay on your machine and go only to your Azure endpoint.

## Project structure

```
Content_Agent/
├── app.py                    Streamlit app: Research, Write Article, Settings, How to Use
├── agent.py                  Command-line research agent (same loop, no UI)
├── master_prompt.py          Research agent system prompt and output format
├── article_writer_prompt.py  Writer agent system prompt
├── parsing.py                Turns the Markdown report into idea cards
├── tests/test_parsing.py     Offline parser tests
├── requirements.txt          Pinned to tested version ranges
├── .env.example              Template for your Azure settings
└── .streamlit/config.toml    App theme
```

## Limits and what is next

- **Cost figures are estimates.** They use GPT-4o list prices ($0.005 input, $0.015 output per 1K tokens); edit the constants for other models.
- **Free search can rate-limit.** DuckDuckGo search needs no key but may throttle heavy use; the agent passes the error to the model and carries on. The library has been renamed to `ddgs`; this repo keeps `duckduckgo-search` 8.x, which was more reliable in testing.
- **Source quality varies.** URLs come from real search results but are not fetched or checked for freshness.
- **Streamlit pinned below 1.57** because the copy button uses `components.html`, which Streamlit plans to remove.

Next: fetch and date-check each source, add a provider switch (OpenAI, Anthropic), save past runs, and score ideas against a creator's own post history.

## Tech

Python, Azure OpenAI (GPT-4o, tool calling), DuckDuckGo Search, Streamlit.

---

Built by [Akash Agrawal](https://github.com/akashag1508), AI Platform Product Manager.
