"""Parse the research agent's Markdown report into structured ideas."""

import re


def parse_ideas(text: str) -> tuple:
    """
    Parse the agent output into a list of idea dicts and a summary string.
    Returns (list_of_ideas, summary_text).
    """
    # Split on idea section headers
    parts = re.split(r'\n### \d+\.', text)

    ideas = []
    for section in parts[1:]:  # skip preamble before first idea
        idea = {}

        # Title is the first non-empty line
        lines = section.strip().splitlines()
        idea["title"] = lines[0].strip() if lines else "Untitled"

        def extract(field_name):
            # Capture everything after the field label up to the next **Field** marker
            # or end of section, across multiple lines.
            # Accept both "**Field:** value" and "**Field**: value"
            pattern = (r'\*\*' + re.escape(field_name) + r'\s*:?\s*\*\*\s*[:\-]?\s*'
                       r'(.+?)(?=\n\s*\*\*[A-Za-z]|\Z)')
            m = re.search(pattern, section, re.DOTALL)
            return m.group(1).strip() if m else ""

        def extract_url(text: str) -> str:
            """Pull the first http(s) URL out of a field value."""
            m = re.search(r'https?://\S+', text)
            if m:
                url = m.group(0).rstrip('.,);>')  # strip trailing punctuation
                return url
            return ""

        idea["content_type"]    = extract("Content Type")
        idea["trend_strength"]  = extract("Trend Strength")
        idea["why_trending"]    = extract("Why It's Trending")
        idea["target_audience"] = extract("Target Audience")
        idea["unique_angle"]    = extract("Unique Angle")
        idea["keywords"]        = extract("Keywords to Target")
        raw_source              = extract("Source")
        idea["source"]          = extract_url(raw_source) or raw_source

        ideas.append(idea)

    # Extract summary (everything after the last ---)
    summary_text = ""
    last_divider = text.rfind("\n---")
    if last_divider != -1:
        tail = text[last_divider + 4:].strip()
        # Make sure we're not capturing a divider that is between ideas
        if "Trend Analysis" in text:
            summary_start = text.find("## 📈 Trend Analysis Summary")
            if summary_start != -1:
                summary_text = text[summary_start:].strip()
                # Trim trailing --- if present
                if summary_text.endswith("---"):
                    summary_text = summary_text[:-3].strip()

    return ideas, summary_text
