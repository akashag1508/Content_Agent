"""
Content Idea Research Agent — Streamlit App
"""

import os
import re
import sys
import json
import html as _html
import urllib.parse
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv, set_key
from openai import AzureOpenAI, NotFoundError, AuthenticationError, APIConnectionError
from duckduckgo_search import DDGS
from master_prompt import MASTER_PROMPT
from article_writer_prompt import WRITER_SYSTEM_PROMPT

# ─── Setup ────────────────────────────────────────────────────────────────────

ENV_FILE = Path(__file__).parent / ".env"
load_dotenv(ENV_FILE)

st.set_page_config(
    page_title="Content Idea Research Agent",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───────────────────────────────────────────────────────────────

st.markdown("""
<style>
    /* Main background */
    .stApp { background-color: #FFFFFF; }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #F8FAFC;
        border-right: 1px solid #E5E7EB;
    }

    /* Idea card */
    .idea-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        padding: 20px;
        margin-bottom: 12px;
        cursor: pointer;
        transition: box-shadow 0.2s, transform 0.2s;
    }
    .idea-card:hover {
        box-shadow: 0 4px 12px rgba(0,0,0,0.12);
        transform: translateY(-1px);
    }

    /* Badge base */
    .badge {
        display: inline-block;
        border-radius: 20px;
        padding: 3px 10px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .badge-viral {
        background: #FEF2F2;
        color: #DC2626;
    }
    .badge-rising {
        background: #FFFBEB;
        color: #D97706;
    }
    .badge-evergreen {
        background: #ECFDF5;
        color: #059669;
    }
    .badge-type {
        background: #EFF6FF;
        color: #1D4ED8;
    }

    /* Idea number circle */
    .idea-number {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 28px;
        height: 28px;
        background: #2563EB;
        color: #FFFFFF;
        border-radius: 50%;
        font-weight: 700;
        font-size: 0.85rem;
        flex-shrink: 0;
    }

    /* Stat card */
    .stat-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 12px;
        padding: 16px;
        text-align: center;
    }

    /* Section label */
    .section-label {
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        color: #9CA3AF;
        margin-bottom: 8px;
    }

    /* Search item */
    .search-item {
        font-size: 0.82rem;
        color: #6B7280;
        padding: 4px 0;
        border-bottom: 1px solid #F3F4F6;
        font-family: monospace;
    }

    /* Source link */
    .source-link {
        color: #2563EB;
        font-size: 0.82rem;
        text-decoration: none;
    }
    .source-link:hover {
        text-decoration: underline;
    }

    /* Topic tag pill */
    .topic-tag {
        display: inline-block;
        background: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-radius: 20px;
        padding: 3px 12px;
        font-size: 0.82rem;
        color: #1D4ED8;
        margin: 3px 4px 3px 0;
    }

    /* Stat pill */
    .stat-pill {
        display: inline-block;
        background: #F8FAFC;
        border: 1px solid #E5E7EB;
        border-radius: 20px;
        padding: 4px 14px;
        font-size: 0.78rem;
        color: #6B7280;
        margin: 3px 4px 3px 0;
    }

    /* Step number circle */
    .step-num {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 32px;
        height: 32px;
        background: #2563EB;
        color: #FFFFFF;
        border-radius: 50%;
        font-weight: 700;
        font-size: 0.9rem;
        flex-shrink: 0;
    }

    /* Input fields */
    .stTextInput input, .stTextArea textarea {
        border-color: #E5E7EB !important;
        border-radius: 8px !important;
        color: #111827 !important;
    }

    /* Button styling */
    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.2s;
    }

    /* Divider */
    hr { border-color: #E5E7EB; }

    /* Hide streamlit branding */
    #MainMenu, footer, header { visibility: hidden; }

    /* Always show sidebar collapse/expand toggle arrow */
    [data-testid="collapsedControl"] {
        visibility: visible !important;
        opacity: 1 !important;
        display: flex !important;
        background: #F8FAFC;
        border: 1px solid #E5E7EB;
        border-radius: 0 8px 8px 0;
        box-shadow: 2px 0 6px rgba(0,0,0,0.08);
    }
    [data-testid="collapsedControl"] svg {
        color: #374151 !important;
    }
</style>
""", unsafe_allow_html=True)


# ─── Session State Defaults ───────────────────────────────────────────────────

def init_state():
    defaults = {
        "results": None,
        "topics": [],
        "total_searches": 0,
        "total_cost": 0.0,
        "runs": 0,
        "search_log": [],
        # Writer agent state
        "selected_idea": None,
        "article_draft": None,
        "article_cost": 0.0,
        "nav_page": "Research",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ─── Helpers ──────────────────────────────────────────────────────────────────

def load_setting(key: str, default: str = "") -> str:
    return os.getenv(key, default)

def save_settings(settings: dict):
    ENV_FILE.touch(exist_ok=True)
    for key, value in settings.items():
        set_key(str(ENV_FILE), key, value)
    load_dotenv(ENV_FILE, override=True)

def settings_complete() -> bool:
    return bool(
        load_setting("AZURE_OPENAI_ENDPOINT") and
        load_setting("AZURE_OPENAI_KEY") and
        load_setting("AZURE_OPENAI_DEPLOYMENT")
    )

def web_search(query: str, max_results: int = 6) -> str:
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        if not results:
            return "No results found."
        return "\n\n---\n\n".join(
            f"Title: {r['title']}\nURL: {r['href']}\nSummary: {r['body']}"
            for r in results
        )
    except Exception as e:
        return f"Search error: {e}"

def copy_button(text: str, label: str = "📋 Copy All Text", key: str = "copy_btn"):
    """Render a clipboard copy button using browser JS."""
    # Use a <script> tag to hold the text so JSON-encoding is safe from
    # HTML attribute escaping issues (double-quotes in article text would
    # break an onclick="...writeText(jsonStr)..." attribute).
    safe_key = re.sub(r'[^a-zA-Z0-9]', '_', key)
    js_text = json.dumps(text)
    components.html(
        f"""
        <script>
        var _cpyText_{safe_key} = {js_text};
        function _doCopy_{safe_key}() {{
            var btn = document.getElementById('_cpybtn_{safe_key}');
            var restore = function() {{
                btn.innerText = {json.dumps(label)};
                btn.style.background = '#2563EB';
            }};
            var done = function() {{
                btn.innerText = '✓ Copied!';
                btn.style.background = '#059669';
                setTimeout(restore, 2000);
            }};
            if (navigator.clipboard && window.isSecureContext) {{
                navigator.clipboard.writeText(_cpyText_{safe_key}).then(done).catch(function() {{
                    fallback(); done();
                }});
            }} else {{
                fallback(); done();
            }}
            function fallback() {{
                var ta = document.createElement('textarea');
                ta.value = _cpyText_{safe_key};
                ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0;';
                document.body.appendChild(ta);
                ta.focus(); ta.select();
                try {{ document.execCommand('copy'); }} catch(e) {{}}
                document.body.removeChild(ta);
            }}
        }}
        </script>
        <button id="_cpybtn_{safe_key}" onclick="_doCopy_{safe_key}()"
            style="background:#2563EB; color:#fff; border:none; padding:8px 18px;
                   border-radius:8px; font-weight:600; cursor:pointer; font-size:14px;
                   transition:background 0.2s; width:100%;">
            {label}
        </button>
        """,
        height=48,
    )


TOOLS = [{
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for current trending topics, news, and content ideas.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query"}
            },
            "required": ["query"]
        }
    }
}]


# ─── Result Parsing ────────────────────────────────────────────────────────────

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
            pattern = (r'\*\*' + re.escape(field_name) + r'\*\*\s*[:\-]?\s*'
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


# ─── Idea Card Rendering ──────────────────────────────────────────────────────

def render_idea_card(idea: dict, index: int):
    """Render a single idea as a styled card with an expander for details."""
    trend_strength = idea.get("trend_strength", "")
    content_type   = idea.get("content_type", "")
    title          = idea.get("title", "Untitled")
    why_trending   = idea.get("why_trending", "")
    source         = idea.get("source", "").strip()

    # Determine trend badge class
    if "Viral" in trend_strength or "viral" in trend_strength:
        trend_class = "viral"
    elif "Rising" in trend_strength or "rising" in trend_strength:
        trend_class = "rising"
    else:
        trend_class = "evergreen"

    # First 3 sentences of why_trending for the card summary
    sentences = re.split(r'(?<=[.!?])\s+', why_trending.strip())
    short_why = " ".join(sentences[:3])
    if short_why and not short_why.endswith((".", "!", "?")):
        short_why += "."

    # Google search URL
    google_url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(title)

    # HTML-escape all user content before embedding in HTML to prevent broken markup
    t_safe  = _html.escape(title)
    sw_safe = _html.escape(short_why)
    ts_safe = _html.escape(trend_strength)
    ct_safe = _html.escape(content_type)

    card_html = f"""
<div class="idea-card">
  <div style="display:flex; align-items:center; gap:10px; margin-bottom:12px; flex-wrap:wrap;">
    <span class="idea-number">{index}</span>
    <span class="badge badge-{trend_class}">{ts_safe}</span>
    <span class="badge badge-type">{ct_safe}</span>
  </div>
  <div style="font-size:1rem; font-weight:700; color:#111827; margin-bottom:8px;">{t_safe}</div>
  <div style="font-size:0.875rem; color:#374151; line-height:1.6; margin-bottom:4px;">{sw_safe}</div>
</div>
"""
    st.markdown(card_html, unsafe_allow_html=True)

    # Render links via Streamlit markdown (reliable href handling)
    link_parts = [f"[🔍 Search Google]({google_url})"]
    if source and source.startswith("http"):
        link_parts.append(f"[📰 View Source]({source})")
    st.markdown("&nbsp;&nbsp;|&nbsp;&nbsp;".join(link_parts))

    col_exp, col_btn = st.columns([3, 1])
    with col_exp:
        with st.expander("See full details", expanded=False):
            st.markdown(f"**Target Audience:** {idea.get('target_audience', '_Not available_')}")
            st.markdown(f"**Unique Angle:** {idea.get('unique_angle', '_Not available_')}")
            st.markdown(f"**Keywords to Target:** {idea.get('keywords', '_Not available_')}")
            if idea.get("why_trending"):
                st.markdown(f"**Full Trend Analysis:** {idea.get('why_trending', '')}")
    with col_btn:
        if st.button("✍️ Write Article", key=f"write_{index}", use_container_width=True):
            st.session_state.selected_idea = idea
            st.session_state.article_draft = None
            st.session_state.nav_page = "Write Article"
            st.rerun()


# ─── Agent ────────────────────────────────────────────────────────────────────

def run_agent(topics: list, max_searches: int, max_cost: float):
    """
    Run the research agent. Yields live updates via st.status context manager.
    Returns (result_text, total_cost, searches_done) or None on error.
    """
    client = AzureOpenAI(
        azure_endpoint=load_setting("AZURE_OPENAI_ENDPOINT"),
        api_key=load_setting("AZURE_OPENAI_KEY"),
        api_version=load_setting("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    )
    deployment = load_setting("AZURE_OPENAI_DEPLOYMENT")
    cost_per_1k_in  = 0.005
    cost_per_1k_out = 0.015

    messages = [
        {"role": "system", "content": MASTER_PROMPT},
        {"role": "user",   "content": (
            f"Research and identify the top 10 trending content ideas for: "
            f"{', '.join(repr(t) for t in topics)}. "
            f"Search the web thoroughly and return findings in the exact format specified."
        )},
    ]

    loop_count = 0
    total_cost = 0.0
    search_log = []

    with st.status("Researching trends...", expanded=True) as status:
        while loop_count < max_searches:
            try:
                response = client.chat.completions.create(
                    model=deployment,
                    messages=messages,
                    tools=TOOLS,
                    tool_choice="auto",
                    max_tokens=4000,
                )
            except NotFoundError:
                st.error(f"Deployment **'{deployment}'** not found. Go to **Settings** and fix the deployment name.")
                return None
            except AuthenticationError:
                st.error("Authentication failed. Check your **API Key** and **Endpoint** in Settings.")
                return None
            except APIConnectionError:
                st.error("Could not connect to Azure. Check your **Endpoint URL** and internet connection.")
                return None

            usage = response.usage
            if usage:
                run_cost = (usage.prompt_tokens / 1000 * cost_per_1k_in +
                            usage.completion_tokens / 1000 * cost_per_1k_out)
                total_cost += run_cost
                if total_cost >= max_cost:
                    st.warning(f"Cost limit reached (${total_cost:.4f}). Stopping early.")
                    break

            msg           = response.choices[0].message
            finish_reason = response.choices[0].finish_reason
            messages.append(msg)

            if finish_reason == "tool_calls" and msg.tool_calls:
                for tool_call in msg.tool_calls:
                    args  = json.loads(tool_call.function.arguments)
                    query = args.get("query", "")

                    search_log.append(query)
                    st.write(f"🔎 Searching: {query}")

                    result = web_search(query)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    })

                loop_count += 1
                continue

            # Done
            if msg.content:
                status.update(label="Research complete!", state="complete", expanded=False)
                return msg.content, total_cost, loop_count

            break

    return None


# ─── Writer Agent ─────────────────────────────────────────────────────────────

def run_writer_agent(idea: dict, instructions: str):
    """
    Call the writer agent (single LLM call — no search loop needed).
    Returns (article_text, cost) or (None, 0.0) on error.
    """
    client = AzureOpenAI(
        azure_endpoint=load_setting("AZURE_OPENAI_ENDPOINT"),
        api_key=load_setting("AZURE_OPENAI_KEY"),
        api_version=load_setting("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    )
    deployment = load_setting("AZURE_OPENAI_DEPLOYMENT")

    idea_brief = (
        f"**Title / Topic:** {idea.get('title', '')}\n"
        f"**Content Type:** {idea.get('content_type', '')}\n"
        f"**Trend Strength:** {idea.get('trend_strength', '')}\n"
        f"**Why It's Trending:** {idea.get('why_trending', '')}\n"
        f"**Target Audience:** {idea.get('target_audience', '')}\n"
        f"**Unique Angle:** {idea.get('unique_angle', '')}\n"
        f"**Keywords to Target:** {idea.get('keywords', '')}"
    )

    user_message = (
        f"Write a draft article based on this content brief:\n\n"
        f"{idea_brief}\n\n"
        f"---\n\n"
        f"## Writing Instructions\n\n"
        f"{instructions}"
    )

    messages = [
        {"role": "system", "content": WRITER_SYSTEM_PROMPT},
        {"role": "user",   "content": user_message},
    ]

    try:
        with st.status("Writing article...", expanded=True) as status:
            st.write("📝 Generating your draft article…")
            response = client.chat.completions.create(
                model=deployment,
                messages=messages,
                max_tokens=4000,
            )
            status.update(label="Draft ready!", state="complete", expanded=False)

        content = response.choices[0].message.content
        cost = 0.0
        if response.usage:
            cost = (
                response.usage.prompt_tokens / 1000 * 0.005 +
                response.usage.completion_tokens / 1000 * 0.015
            )
        return content, cost

    except NotFoundError:
        st.error(f"Deployment **'{deployment}'** not found. Go to **Settings** and fix the deployment name.")
        return None, 0.0
    except AuthenticationError:
        st.error("Authentication failed. Check your **API Key** and **Endpoint** in Settings.")
        return None, 0.0
    except APIConnectionError:
        st.error("Could not connect to Azure. Check your **Endpoint URL** and internet connection.")
        return None, 0.0


# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("""
    <div style='padding: 8px 0 20px 0;'>
        <div style='font-size:1.5rem; font-weight:800; color:#111827;'>🔍 Idea Agent</div>
        <div style='font-size:0.78rem; color:#6B7280; margin-top:4px;'>
            AI-powered content trend research
        </div>
    </div>
    """, unsafe_allow_html=True)

    NAV_OPTIONS = ["Research", "Write Article", "Settings", "How to Use"]
    page = st.radio(
        "Navigation",
        NAV_OPTIONS,
        index=NAV_OPTIONS.index(st.session_state.nav_page),
        label_visibility="collapsed"
    )
    st.session_state.nav_page = page

    st.markdown("<hr>", unsafe_allow_html=True)

    # Session stats
    st.markdown('<div class="section-label">Session Stats</div>', unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Runs", st.session_state.runs)
    with col2:
        st.metric("Searches", st.session_state.total_searches)
    with col3:
        st.metric("Cost", f"${st.session_state.total_cost:.2f}")

    st.markdown("<hr>", unsafe_allow_html=True)

    # Connection status
    if settings_complete():
        dep = load_setting("AZURE_OPENAI_DEPLOYMENT")
        st.markdown(
            f'<div style="font-size:0.82rem; color:#059669; font-weight:600;">● Connected</div>'
            f'<div style="font-size:0.75rem; color:#6B7280; margin-top:2px;">{dep}</div>',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            '<div style="font-size:0.82rem; color:#EF4444; font-weight:600;">● Not configured</div>'
            '<div style="font-size:0.75rem; color:#6B7280; margin-top:2px;">Go to Settings</div>',
            unsafe_allow_html=True
        )


# ═══════════════════════════════════════════════════════════════════════════════
#  RESEARCH PAGE
# ═══════════════════════════════════════════════════════════════════════════════

if page == "Research":

    st.markdown("""
    <div style='margin-bottom:24px;'>
        <h1 style='color:#111827; font-size:1.8rem; font-weight:800; margin:0;'>
            Content Idea Research
        </h1>
        <p style='color:#6B7280; margin-top:6px; font-size:0.9rem;'>
            Enter your topics and the AI agent will search the web to find the top 10 trending content ideas.
        </p>
    </div>
    """, unsafe_allow_html=True)

    if not settings_complete():
        st.warning("Azure OpenAI is not configured. Go to **Settings** to add your credentials.")

    # Input card
    with st.container():
        st.markdown(
            '<div style="background:#FFFFFF; border:1px solid #E5E7EB; border-radius:16px; padding:24px; margin-bottom:20px;">',
            unsafe_allow_html=True
        )
        st.markdown('<div class="section-label">Topics to Research</div>', unsafe_allow_html=True)

        topics_input = st.text_area(
            "topics",
            placeholder="Enter one topic per line, e.g.:\nAI tools\ncontent marketing\npersonal finance",
            height=120,
            label_visibility="collapsed",
        )

        col1, col2 = st.columns([2, 1])
        with col1:
            with st.expander("Advanced Options"):
                max_searches = st.slider("Max web searches", 3, 20, 5,
                    help="More searches = better results but higher cost")
                max_cost = st.number_input("Cost limit per run ($)", 0.10, 5.0, 0.50, 0.10,
                    help="Agent stops if estimated cost reaches this amount")
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            run_btn = st.button(
                "Start Research →",
                type="primary",
                use_container_width=True,
                disabled=not settings_complete()
            )
        st.markdown('</div>', unsafe_allow_html=True)

    # Run agent
    if run_btn and topics_input.strip():
        topics = [t.strip() for t in topics_input.strip().splitlines() if t.strip()]
        st.session_state.topics  = topics
        st.session_state.results = None

        # Topic tags
        tags_html = "".join(f'<span class="topic-tag">{t}</span>' for t in topics)
        st.markdown(f'<div style="margin-bottom:16px;">{tags_html}</div>', unsafe_allow_html=True)

        outcome = run_agent(topics, max_searches, max_cost)

        if outcome:
            result_text, cost, searches_done = outcome

            # Update session state
            st.session_state.results         = result_text
            st.session_state.total_searches += searches_done
            st.session_state.total_cost     += cost
            st.session_state.runs           += 1
            st.session_state.search_log      = []

            st.rerun()
        else:
            st.error("Research failed. Check your Settings and try again.")

    elif run_btn:
        st.warning("Please enter at least one topic.")

    # Display results
    if st.session_state.results:
        result_text = st.session_state.results

        # Stat pills row
        st.markdown(
            f'<div style="margin-bottom:20px;">'
            f'<span class="stat-pill">🔎 {st.session_state.total_searches} total searches</span>'
            f'<span class="stat-pill">💰 ~${st.session_state.total_cost:.4f} total cost</span>'
            f'<span class="stat-pill">📅 {datetime.now().strftime("%H:%M %d %b %Y")}</span>'
            f'</div>',
            unsafe_allow_html=True
        )

        # Parse and render ideas
        ideas, summary_text = parse_ideas(result_text)

        if ideas:
            st.markdown('<div class="section-label" style="margin-bottom:12px;">Top 10 Ideas</div>', unsafe_allow_html=True)
            for i, idea in enumerate(ideas, 1):
                render_idea_card(idea, i)
        else:
            # Fallback: render raw markdown if parsing failed
            st.markdown(result_text)

        # Summary expander
        if summary_text:
            with st.expander("📈 Trend Analysis Summary", expanded=False):
                st.markdown(summary_text)

        st.markdown("<br>", unsafe_allow_html=True)

        # Download button
        topics_label = ", ".join(st.session_state.topics)
        md_content = (
            f"# Content Ideas Research Report\n\n"
            f"**Generated:** {datetime.now().strftime('%B %d, %Y at %H:%M')}\n\n"
            f"**Topics:** {topics_label}\n\n---\n\n"
            f"{result_text}"
        )
        col_dl, col_cp = st.columns([2, 1])
        with col_dl:
            st.download_button(
                label="Download Report as Markdown",
                data=md_content.encode("utf-8"),
                file_name=f"content_ideas_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                mime="text/markdown",
            )
        with col_cp:
            copy_button(md_content, label="📋 Copy All Text", key="copy_research")

    elif not run_btn:
        # Placeholder when no results
        st.markdown("""
        <div style="background:#F8FAFC; border:1px solid #E5E7EB; border-radius:16px; padding:40px; text-align:center; margin-top:16px;">
            <div style="font-size:2.5rem; margin-bottom:12px;">🔍</div>
            <div style="font-size:1.1rem; font-weight:700; color:#111827; margin-bottom:8px;">Ready to Research</div>
            <div style="font-size:0.9rem; color:#6B7280; max-width:400px; margin:0 auto;">
                Enter one or more topics above and click <strong>Start Research</strong>.
                The AI agent will search the web and return the top 10 trending content ideas.
            </div>
        </div>
        """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  WRITE ARTICLE PAGE
# ═══════════════════════════════════════════════════════════════════════════════

elif page == "Write Article":

    st.markdown("""
    <div style='margin-bottom:24px;'>
        <h1 style='color:#111827; font-size:1.8rem; font-weight:800; margin:0;'>
            ✍️ Article Writer
        </h1>
        <p style='color:#6B7280; margin-top:6px; font-size:0.9rem;'>
            Select a topic from Research, add your writing instructions, and the AI will draft the article.
        </p>
    </div>
    """, unsafe_allow_html=True)

    if not settings_complete():
        st.warning("Azure OpenAI is not configured. Go to **Settings** to add your credentials.")

    # ── Step 1: Show selected idea (or prompt to select one) ──────────────────

    selected_idea = st.session_state.get("selected_idea")

    if selected_idea:
        title        = selected_idea.get("title", "")
        content_type = selected_idea.get("content_type", "")
        trend        = selected_idea.get("trend_strength", "")
        why          = selected_idea.get("why_trending", "")
        preview      = why[:220] + ("…" if len(why) > 220 else "")

        st.markdown(
            f'<div style="background:#EFF6FF; border:1px solid #BFDBFE; border-radius:12px;'
            f' padding:16px 20px; margin-bottom:20px;">'
            f'  <div style="font-size:0.7rem; font-weight:700; letter-spacing:1.2px;'
            f'       text-transform:uppercase; color:#93C5FD; margin-bottom:6px;">Selected Topic</div>'
            f'  <div style="font-weight:700; color:#1D4ED8; font-size:1rem; margin-bottom:4px;">{title}</div>'
            f'  <div style="color:#374151; font-size:0.82rem; margin-bottom:6px;">'
            f'    {content_type} · {trend}</div>'
            f'  <div style="color:#6B7280; font-size:0.82rem; line-height:1.55;">{preview}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        if st.button("← Change Topic", key="change_topic"):
            st.session_state.selected_idea = None
            st.session_state.article_draft = None
            st.session_state.nav_page = "Research"
            st.rerun()

    else:
        st.markdown("""
        <div style="background:#FFFBEB; border:1px solid #FDE68A; border-radius:12px;
                    padding:20px; margin-bottom:20px;">
            <div style="font-weight:600; color:#92400E; margin-bottom:4px;">No topic selected yet</div>
            <div style="color:#78350F; font-size:0.88rem;">
                Go to <strong>Research</strong>, run the agent, then click
                <strong>"✍️ Write Article"</strong> on any idea card.
            </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("Go to Research →", type="primary"):
            st.session_state.nav_page = "Research"
            st.rerun()

    # ── Step 2: Writing instructions ─────────────────────────────────────────

    if selected_idea:
        st.markdown(
            '<div class="section-label" style="margin-top:8px; margin-bottom:6px;">Writing Instructions</div>',
            unsafe_allow_html=True,
        )

        DEFAULT_INSTRUCTIONS = """\
Write a well-structured, engaging article of approximately 800–1200 words.

**Tone:** Informative and professional, yet accessible and conversational
**Format:**
- Compelling headline (can differ from the brief title if it's stronger)
- Hook introduction — 150–200 words that pull the reader in
- 3–4 main sections with H2 headings
- Bullet points or numbered lists where they aid clarity
- Strong conclusion with a key takeaway and a call-to-action

**Style:**
- Be specific and concrete — no generic advice
- Use data, real-world examples, or scenarios wherever possible
- Naturally incorporate the target keywords (don't stuff)
- Write for the stated target audience"""

        if "writer_instructions" not in st.session_state:
            st.session_state.writer_instructions = DEFAULT_INSTRUCTIONS

        instructions = st.text_area(
            "writing_instructions",
            value=st.session_state.writer_instructions,
            height=260,
            label_visibility="collapsed",
            placeholder="Tell the AI how to write: tone, length, format, style, audience…",
        )
        st.session_state.writer_instructions = instructions

        st.markdown(
            '<div style="font-size:0.78rem; color:#9CA3AF; margin-bottom:12px;">'
            'Edit the instructions above to control tone, length, format, and style. '
            'The agent will follow them precisely.'
            '</div>',
            unsafe_allow_html=True,
        )

        write_btn = st.button(
            "Write Draft →",
            type="primary",
            disabled=not settings_complete(),
        )

        if write_btn:
            if not instructions.strip():
                st.warning("Please provide writing instructions before running.")
            else:
                draft, cost = run_writer_agent(selected_idea, instructions)
                if draft:
                    st.session_state.article_draft = draft
                    st.session_state.article_cost  = cost
                    st.session_state.total_cost   += cost
                    st.rerun()
                else:
                    st.error("Writing failed. Check your Settings and try again.")

    # ── Step 3: Display draft ─────────────────────────────────────────────────

    if st.session_state.get("article_draft") and selected_idea:
        draft = st.session_state.article_draft

        st.markdown("<hr>", unsafe_allow_html=True)

        # Header row: label | cost | Copy Article button (at the top of the box)
        col_label, col_cost, col_cp = st.columns([3, 1, 1])
        with col_label:
            st.markdown(
                '<div class="section-label" style="margin-bottom:8px;">Draft Article</div>',
                unsafe_allow_html=True,
            )
        with col_cost:
            st.markdown(
                f'<div style="text-align:right; font-size:0.78rem; color:#9CA3AF; padding-top:6px;">'
                f'~${st.session_state.article_cost:.4f}</div>',
                unsafe_allow_html=True,
            )
        with col_cp:
            copy_button(draft, label="📋 Copy Article", key="copy_article")

        with st.expander("Preview (rendered)", expanded=True):
            st.markdown(draft)

        with st.expander("Raw Markdown", expanded=False):
            st.code(draft, language="markdown")

        title_slug = (
            selected_idea.get("title", "article")[:50]
            .replace(" ", "_")
            .lower()
        )
        col_dl, col_rw = st.columns([2, 1])
        with col_dl:
            st.download_button(
                label="Download Draft as Markdown",
                data=draft.encode("utf-8"),
                file_name=f"draft_{title_slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                mime="text/markdown",
            )
        with col_rw:
            if st.button("Re-write with Updated Instructions", use_container_width=True):
                st.session_state.article_draft = None
                st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
#  SETTINGS PAGE
# ═══════════════════════════════════════════════════════════════════════════════

elif page == "Settings":

    st.markdown("""
    <div style='margin-bottom:24px;'>
        <h1 style='color:#111827; font-size:1.8rem; font-weight:800; margin:0;'>Settings</h1>
        <p style='color:#6B7280; margin-top:6px; font-size:0.9rem;'>
            Configure your Azure OpenAI connection. Values are saved to your local .env file.
        </p>
    </div>
    """, unsafe_allow_html=True)

    col_form, col_guide = st.columns([3, 2])

    with col_form:
        with st.form("settings_form"):
            st.markdown('<div class="section-label">Azure OpenAI Configuration</div>', unsafe_allow_html=True)
            endpoint = st.text_input(
                "Endpoint URL",
                value=load_setting("AZURE_OPENAI_ENDPOINT"),
                placeholder="https://your-resource.openai.azure.com/",
                help="Azure Portal → Your OpenAI resource → Keys and Endpoint"
            )
            api_key = st.text_input(
                "API Key",
                value=load_setting("AZURE_OPENAI_KEY"),
                type="password",
                placeholder="Paste your Azure OpenAI Key here",
                help="Azure Portal → Your OpenAI resource → Keys and Endpoint → Key 1"
            )
            deployment = st.text_input(
                "Deployment Name",
                value=load_setting("AZURE_OPENAI_DEPLOYMENT"),
                placeholder="e.g. gpt-4o or my-gpt4-deployment",
                help="Azure OpenAI Studio → Deployments → Name column"
            )
            api_version = st.selectbox(
                "API Version",
                ["2024-12-01-preview", "2024-08-01-preview", "2024-05-01-preview"],
                index=0,
                help="Leave as default unless you have a specific requirement"
            )
            max_cost = st.number_input(
                "Default Cost Limit per Run ($)",
                min_value=0.10, max_value=10.0,
                value=float(load_setting("MAX_COST_USD", "0.50")),
                step=0.10,
                help="Agent stops if estimated spend hits this limit"
            )
            submitted = st.form_submit_button("Save Settings", type="primary", use_container_width=True)

        if submitted:
            if not endpoint or not api_key or not deployment:
                st.error("Endpoint, API Key, and Deployment Name are all required.")
            else:
                save_settings({
                    "AZURE_OPENAI_ENDPOINT":    endpoint.rstrip("/") + "/",
                    "AZURE_OPENAI_KEY":         api_key,
                    "AZURE_OPENAI_DEPLOYMENT":  deployment,
                    "AZURE_OPENAI_API_VERSION": api_version,
                    "MAX_COST_USD":             str(round(max_cost, 2)),
                })
                st.success("Settings saved! You can now go to Research.")

        # Test Connection button (outside form)
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Test Connection", use_container_width=True):
            ep  = load_setting("AZURE_OPENAI_ENDPOINT")
            key = load_setting("AZURE_OPENAI_KEY")
            dep = load_setting("AZURE_OPENAI_DEPLOYMENT")
            ver = load_setting("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
            if not ep or not key or not dep:
                st.error("Save your settings first before testing the connection.")
            else:
                try:
                    test_client = AzureOpenAI(
                        azure_endpoint=ep,
                        api_key=key,
                        api_version=ver,
                    )
                    test_client.models.list()
                    st.success(f"Connection successful! Deployment **{dep}** is reachable.")
                except AuthenticationError:
                    st.error("Authentication failed. Check your API Key and Endpoint.")
                except NotFoundError:
                    st.error(f"Deployment '{dep}' not found. Check the deployment name.")
                except APIConnectionError:
                    st.error("Could not connect. Check your Endpoint URL and internet connection.")
                except Exception as e:
                    st.error(f"Connection error: {e}")

    with col_guide:
        st.markdown("""
        <div style="background:#F8FAFC; border:1px solid #E5E7EB; border-radius:16px; padding:24px;">
            <div class="section-label">Where to Find These Values</div>
            <div style="margin-bottom:14px;">
                <div style="font-weight:600; color:#111827; font-size:0.9rem; margin-bottom:4px;">Endpoint URL</div>
                <div style="color:#6B7280; font-size:0.83rem;">Azure Portal → Your OpenAI resource → <em>Keys and Endpoint</em></div>
            </div>
            <div style="margin-bottom:14px;">
                <div style="font-weight:600; color:#111827; font-size:0.9rem; margin-bottom:4px;">API Key</div>
                <div style="color:#6B7280; font-size:0.83rem;">Same page → <em>Key 1</em> or <em>Key 2</em></div>
            </div>
            <div style="margin-bottom:14px;">
                <div style="font-weight:600; color:#111827; font-size:0.9rem; margin-bottom:4px;">Deployment Name</div>
                <div style="color:#6B7280; font-size:0.83rem;">Azure OpenAI Studio → <em>Deployments</em> → Name column</div>
            </div>
            <div>
                <div style="font-weight:600; color:#111827; font-size:0.9rem; margin-bottom:4px;">API Version</div>
                <div style="color:#6B7280; font-size:0.83rem;">Leave as default unless you have a specific requirement.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  HOW TO USE PAGE
# ═══════════════════════════════════════════════════════════════════════════════

elif page == "How to Use":

    # Hero section
    st.markdown("""
    <div style="background:#EFF6FF; border:1px solid #BFDBFE; border-radius:16px; padding:32px; margin-bottom:28px; text-align:center;">
        <div style="font-size:2.5rem; margin-bottom:12px;">🔍</div>
        <h1 style="color:#111827; font-size:1.8rem; font-weight:800; margin:0 0 10px 0;">Content Idea Research Agent</h1>
        <p style="color:#374151; font-size:0.95rem; max-width:560px; margin:0 auto; line-height:1.7;">
            An AI agent powered by <strong>Azure OpenAI (GPT-4o)</strong> that autonomously searches the web
            using <strong>DuckDuckGo</strong> to find the most trending content ideas for any topic you provide.
            Get a structured report with the <strong>Top 10 Content Ideas</strong> ranked by trending potential.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Steps
    st.markdown('<div class="section-label" style="margin-bottom:16px;">Getting Started — 5 Steps</div>', unsafe_allow_html=True)

    steps = [
        ("Configure Settings",
         "Go to <strong>Settings</strong> and add your Azure OpenAI Endpoint, API Key, and Deployment Name. These are saved locally to your .env file and never shared."),
        ("Enter Your Topics",
         "Go to <strong>Research</strong> and type one topic per line (e.g. 'AI tools', 'fitness', 'crypto'). You can mix unrelated topics."),
        ("Set Limits (Optional)",
         "Expand <strong>Advanced Options</strong> to set how many searches to run and your cost cap. Default is 8 searches and $0.50 max."),
        ("Start Research",
         "Click <strong>Start Research</strong>. The agent searches the web, analyses trends, and builds your report. This takes 30–90 seconds."),
        ("Download Report",
         "Once done, browse the results on screen or click <strong>Download</strong> to save the full report as a Markdown file."),
    ]

    for i, (title, desc) in enumerate(steps, 1):
        col_num, col_content = st.columns([1, 10])
        with col_num:
            st.markdown(f'<div style="margin-top:6px;"><span class="step-num">{i}</span></div>', unsafe_allow_html=True)
        with col_content:
            st.markdown(f"""
            <div style="padding:8px 0; border-bottom:1px solid #F3F4F6;">
                <div style="color:#111827; font-weight:600; margin-bottom:4px;">{title}</div>
                <div style="color:#6B7280; font-size:0.88rem;">{desc}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # FAQ
    st.markdown('<div class="section-label" style="margin-bottom:12px;">Frequently Asked Questions</div>', unsafe_allow_html=True)

    with st.expander("How much does it cost to run?"):
        st.markdown("""
GPT-4o on Azure costs approximately **$0.005 per 1K input tokens** and **$0.015 per 1K output tokens**.
A typical research run uses around **10,000–20,000 tokens total**, costing roughly **$0.05–$0.15 per run**.
The default cost cap is $0.50, which is very safe for normal usage.
        """)

    with st.expander("Why does the agent do multiple searches?"):
        st.markdown("""
The AI agent breaks your topic into several targeted search queries (e.g. "trending AI tools 2025",
"viral AI content Reddit", "top AI YouTube topics") to get a well-rounded view of what's trending.
More searches = more accurate and diverse results.
        """)

    with st.expander("Is my API key stored safely?"):
        st.markdown("""
Yes. Your API key is saved only to your local `.env` file on your machine and is never sent
anywhere other than the Azure OpenAI API. It is never stored in the cloud or shared.
        """)

    with st.expander("What if I get a 'DeploymentNotFound' error?"):
        st.markdown("""
This means the **Deployment Name** in Settings does not match what you created in Azure.
Go to **Azure OpenAI Studio → Deployments** and copy the exact name from the **Name** column
(not the model name). Paste it into Settings and save.
        """)

    with st.expander("What is the Source URL field in results?"):
        st.markdown("""
Each content idea now includes a **Source URL** — a real link to a trending article, forum post,
or news item that the agent found during its web research. This helps you verify the trend and
dive deeper into the source material. Click **View Source** on any idea card to open it.
        """)
