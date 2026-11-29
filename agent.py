"""
Content Idea Research Agent
----------------------------
Uses Azure OpenAI (GPT-4o) with DuckDuckGo web search to find the top 10
trending content ideas for any set of topics you provide.

Usage:
    python agent.py

Requirements:
    Set the following in your .env file:
        AZURE_OPENAI_ENDPOINT  — e.g. https://your-resource.openai.azure.com/
        AZURE_OPENAI_KEY       — your Azure OpenAI API key
        AZURE_OPENAI_DEPLOYMENT — your deployment name e.g. gpt-4o
        AZURE_OPENAI_API_VERSION — e.g. 2024-12-01-preview
"""

import os
import sys
import json
from datetime import datetime
from openai import AzureOpenAI, NotFoundError, AuthenticationError, APIConnectionError
from dotenv import load_dotenv
from duckduckgo_search import DDGS
from master_prompt import MASTER_PROMPT

load_dotenv()

# Fix Windows terminal Unicode encoding
sys.stdout.reconfigure(encoding="utf-8")


# ─── Configuration ────────────────────────────────────────────────────────────

DEPLOYMENT     = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
API_VERSION    = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
MAX_TOKENS     = 4000
MAX_TOOL_LOOPS = 10   # max search rounds per run (the model may run several searches per round)

# Cost guard — GPT-4o pricing (per 1K tokens, adjust if using a different model)
COST_PER_1K_INPUT  = 0.005   # $0.005 per 1K input tokens
COST_PER_1K_OUTPUT = 0.015   # $0.015 per 1K output tokens
MAX_COST_USD       = float(os.getenv("MAX_COST_USD", "0.50"))  # default $0.50 limit per run


# ─── Web Search Tool ──────────────────────────────────────────────────────────

def web_search(query: str, max_results: int = 6) -> str:
    """Run a DuckDuckGo search and return formatted results."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        if not results:
            return "No results found for this query."
        lines = []
        for r in results:
            lines.append(f"Title: {r['title']}\nURL: {r['href']}\nSummary: {r['body']}")
        return "\n\n---\n\n".join(lines)
    except Exception as e:
        return f"Search error: {str(e)}"


# Tool schema passed to GPT
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current trending topics, news, and content ideas.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query to look up"
                    }
                },
                "required": ["query"]
            }
        }
    }
]


# ─── Input ────────────────────────────────────────────────────────────────────

def get_topics_from_user() -> list[str]:
    """Interactively collect topics from the user."""
    print()
    print("=" * 56)
    print("   Content Idea Research Agent")
    print("   Powered by Azure OpenAI + DuckDuckGo Search")
    print("=" * 56)
    print()
    print("Enter the topics you want to research (one per line).")
    print("Press Enter on an empty line when done.\n")

    topics: list[str] = []
    while True:
        try:
            raw = input(f"  Topic {len(topics) + 1}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not raw:
            if topics:
                break
            print("  Please enter at least one topic.\n")
        else:
            topics.append(raw)

    return topics


# ─── Agent Loop ───────────────────────────────────────────────────────────────

def run_research_agent(topics: list[str]) -> str | None:
    """
    Agentic loop using Azure OpenAI tool calling.
    GPT decides when and what to search; we execute the searches
    and feed results back until GPT produces a final answer.
    """
    client = AzureOpenAI(
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_key=os.getenv("AZURE_OPENAI_KEY"),
        api_version=API_VERSION,
    )

    topics_formatted = ", ".join(f'"{t}"' for t in topics)
    user_message = (
        f"Research and identify the top 10 trending content ideas for these topics: "
        f"{topics_formatted}.\n\n"
        f"Today's date is {datetime.now():%B %d, %Y}. "
        f"Search the web thoroughly to find what is actually trending right now. "
        f"Return your findings using the exact output format specified."
    )

    messages = [
        {"role": "system", "content": MASTER_PROMPT},
        {"role": "user",   "content": user_message},
    ]

    print(f"\n  Agent started — researching: {', '.join(topics)}")
    print(f"  Limit: up to {MAX_TOOL_LOOPS} searches / max ${MAX_COST_USD:.2f} per run")
    print("  Searching the web for trends...\n")

    loop_count  = 0
    total_cost  = 0.0
    total_input_tokens  = 0
    total_output_tokens = 0

    while loop_count < MAX_TOOL_LOOPS:
        try:
            response = client.chat.completions.create(
                model=DEPLOYMENT,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=MAX_TOKENS,
            )
        except NotFoundError:
            print(f"\n  Error: Deployment '{DEPLOYMENT}' not found.")
            print("  Fix: Open .env and set AZURE_OPENAI_DEPLOYMENT to the exact name")
            print("       shown in Azure OpenAI Studio → Deployments.")
            sys.exit(1)
        except AuthenticationError:
            print("\n  Error: Invalid Azure API key or endpoint.")
            print("  Fix: Check AZURE_OPENAI_KEY and AZURE_OPENAI_ENDPOINT in your .env file.")
            sys.exit(1)
        except APIConnectionError:
            print("\n  Error: Could not connect to Azure OpenAI.")
            print("  Fix: Check your AZURE_OPENAI_ENDPOINT and internet connection.")
            sys.exit(1)

        # Track token usage and cost
        usage = response.usage
        if usage:
            total_input_tokens  += usage.prompt_tokens
            total_output_tokens += usage.completion_tokens
            run_cost = (usage.prompt_tokens / 1000 * COST_PER_1K_INPUT +
                        usage.completion_tokens / 1000 * COST_PER_1K_OUTPUT)
            total_cost += run_cost

            if total_cost >= MAX_COST_USD:
                print(f"\n  Cost limit reached (${total_cost:.4f} >= ${MAX_COST_USD:.2f}). Stopping.")
                break

        message       = response.choices[0].message
        finish_reason = response.choices[0].finish_reason

        # Append assistant message to history
        messages.append(message)

        if finish_reason == "tool_calls" and message.tool_calls:
            for tool_call in message.tool_calls:
                args   = json.loads(tool_call.function.arguments)
                query  = args.get("query", "")
                print(f"  [round {loop_count + 1}/{MAX_TOOL_LOOPS}] Searching: {query}")
                result = web_search(query)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                })

            loop_count += 1
            continue

        # finish_reason == "stop" — final answer ready
        if message.content:
            print(f"\n  Done — {loop_count} searches | "
                  f"~{total_input_tokens + total_output_tokens} tokens | "
                  f"~${total_cost:.4f} cost")
            return message.content

        break

    # Budget exhausted before the model wrote its report: ask for the final
    # answer from the research gathered so far instead of discarding it.
    print("  Search/cost budget reached — writing report from research so far...")
    if messages and getattr(messages[-1], "tool_calls", None):
        messages.pop()  # drop an unanswered tool-call turn
    messages.append({"role": "user", "content":
        "Stop searching. Using only the research gathered so far, write the final "
        "report now in the exact output format specified."})
    try:
        response = client.chat.completions.create(
            model=DEPLOYMENT, messages=messages, max_tokens=MAX_TOKENS,
        )
    except Exception as e:
        print(f"  Could not produce final report: {e}")
        return None
    if response.usage:
        total_cost += (response.usage.prompt_tokens / 1000 * COST_PER_1K_INPUT +
                       response.usage.completion_tokens / 1000 * COST_PER_1K_OUTPUT)
    print(f"  Done — {loop_count} search rounds | ~${total_cost:.4f} cost")
    return response.choices[0].message.content


# ─── Output ───────────────────────────────────────────────────────────────────

def display_results(result: str) -> None:
    print()
    print("=" * 62)
    print("  CONTENT RESEARCH RESULTS")
    print("=" * 62)
    print()
    print(result)
    print()


def save_to_markdown(topics: list[str], result: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename  = f"content_ideas_{timestamp}.md"

    with open(filename, "w", encoding="utf-8") as f:
        f.write("# Content Idea Research Report\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%B %d, %Y at %H:%M')}\n\n")
        f.write(f"**Topics:** {', '.join(topics)}\n\n")
        f.write("---\n\n")
        f.write(result)
        f.write("\n")

    return filename


# ─── Entry Point ──────────────────────────────────────────────────────────────

def main() -> None:
    # Validate required env vars
    missing = [v for v in ["AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_KEY"]
               if not os.getenv(v)]
    if missing:
        print(f"Error: Missing environment variables: {', '.join(missing)}")
        print("Add them to your .env file and try again.")
        sys.exit(1)

    topics = get_topics_from_user()
    if not topics:
        print("No topics provided. Exiting.")
        sys.exit(0)

    # Confirm before spending credits
    print(f"\n  Topics : {', '.join(topics)}")
    print(f"  Model  : {DEPLOYMENT}")
    print(f"  Limit  : max ${MAX_COST_USD:.2f} per run  |  max {MAX_TOOL_LOOPS} searches")
    confirm = input("\n  Start research? (y/n): ").strip().lower()
    if confirm != "y":
        print("  Cancelled.")
        sys.exit(0)

    result = run_research_agent(topics)

    if result:
        display_results(result)
        filename = save_to_markdown(topics, result)
        print(f"Report saved to: {filename}\n")
    else:
        print("\nResearch did not produce results. Please try again.\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
