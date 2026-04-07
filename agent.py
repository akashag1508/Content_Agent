"""
Content Idea Research Agent
----------------------------
Uses Claude claude-opus-4-6 with real-time web search to find the top 10 trending
content ideas for any set of topics you provide.

Usage:
    python agent.py

Requirements:
    ANTHROPIC_API_KEY environment variable must be set.
"""

import os
import sys
from datetime import datetime
import anthropic
from master_prompt import MASTER_PROMPT


# ─── Configuration ────────────────────────────────────────────────────────────

MODEL = "claude-opus-4-6"
MAX_TOKENS = 8000
MAX_CONTINUATIONS = 6   # Max pause_turn loops before giving up


# ─── Input ────────────────────────────────────────────────────────────────────

def get_topics_from_user() -> list[str]:
    """Interactively collect topics from the user."""
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║        Content Idea Research Agent  🔍               ║")
    print("║  Powered by Claude claude-opus-4-6 + Live Web Search       ║")
    print("╚══════════════════════════════════════════════════════╝")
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
            print("  ⚠️  Please enter at least one topic.\n")
        else:
            topics.append(raw)

    return topics


# ─── Agent ────────────────────────────────────────────────────────────────────

def run_research_agent(topics: list[str]) -> str | None:
    """
    Run the agentic research loop.

    Uses the server-side web_search tool — Claude autonomously decides
    when and what to search. Handles pause_turn (server loop limit) by
    re-sending the conversation to let Claude continue.
    """
    client = anthropic.Anthropic()

    topics_formatted = ", ".join(f'"{t}"' for t in topics)
    user_message = (
        f"Research and identify the top 10 trending content ideas for these topics: "
        f"{topics_formatted}.\n\n"
        f"Search the web thoroughly — find what's actually trending right now, "
        f"what audiences are engaging with, and what has strong viral or growth potential. "
        f"Return your findings using the exact output format specified."
    )

    tools = [
        {"type": "web_search_20260209", "name": "web_search"}
    ]

    messages: list[dict] = [{"role": "user", "content": user_message}]

    print(f"\n🤖  Agent started — researching: {', '.join(topics)}")
    print("🔎  Searching the web for trends...\n")

    continuations = 0

    while continuations <= MAX_CONTINUATIONS:
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            thinking={"type": "adaptive"},
            system=MASTER_PROMPT,
            tools=tools,
            messages=messages,
        )

        if response.stop_reason == "pause_turn":
            # Server-side search tool hit its iteration limit.
            # Append the assistant turn and loop — Claude will pick up where it left off.
            continuations += 1
            print(f"  🔄  Continuing research (pass {continuations}/{MAX_CONTINUATIONS})...")
            messages.append({"role": "assistant", "content": response.content})
            continue

        # stop_reason == "end_turn" (or unexpected) — extract the text response
        for block in response.content:
            if getattr(block, "type", None) == "text":
                return block.text

        # No text block found — break out
        break

    print("  ⚠️  Research loop exceeded maximum continuations.")
    return None


# ─── Output ───────────────────────────────────────────────────────────────────

def display_results(result: str) -> None:
    """Print results to the terminal with a nice header."""
    print()
    print("═" * 62)
    print("  📊  CONTENT RESEARCH RESULTS")
    print("═" * 62)
    print()
    print(result)
    print()


def save_to_markdown(topics: list[str], result: str) -> str:
    """Save the research report to a timestamped markdown file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"content_ideas_{timestamp}.md"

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
    # Validate API key early
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("❌  ANTHROPIC_API_KEY is not set.")
        print("    Export it with: export ANTHROPIC_API_KEY=your_key_here")
        sys.exit(1)

    topics = get_topics_from_user()
    if not topics:
        print("No topics provided. Exiting.")
        sys.exit(0)

    result = run_research_agent(topics)

    if result:
        display_results(result)
        filename = save_to_markdown(topics, result)
        print(f"✅  Report saved to: {filename}\n")
    else:
        print("\n❌  Research did not produce results. Please try again.\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
