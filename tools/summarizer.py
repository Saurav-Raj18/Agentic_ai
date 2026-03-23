"""
tools/summarizer.py
────────────────────
LangGraph node: sends collected articles + trends to the LLM and asks it
to produce a structured HTML digest.

Why HTML?  The email node uses it directly — links are preserved and
Gmail renders it beautifully.

The prompt is carefully engineered to:
  • Keep the output length predictable.
  • Always include clickable article links.
  • Group by topic.
  • Highlight top trending keywords.
"""
from __future__ import annotations
import logging
from typing import TYPE_CHECKING

import openai
import httpx

from config.settings import OPENAI_API_KEY, OPENAI_MODEL
from agents.state import AgentState

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a professional news editor and analyst.
Your job is to produce a concise, well-structured HTML email digest.

Rules:
- Use clean HTML with inline styles (no external CSS).
- Group articles under <h3> topic headings.
- For each article: show title as a hyperlink, then 1-2 sentence summary.
- Add a "Trending Now" section listing the top trending keywords and their related searches.
- Keep the total length under 1500 words.
- Be factual and neutral.
- Do NOT include any markdown — only HTML.
- Use a light, readable font style: font-family: Arial, sans-serif; font-size: 15px; line-height: 1.6; color: #222;
"""

def _build_human_prompt(state: "AgentState") -> str:
    """Build the prompt that lists all fetched articles and trends."""
    lines: list[str] = ["Here is the raw data. Please produce the HTML digest:\n"]

    # ── Articles ───────────────────────────────────────────────────────────
    lines.append("=== ARTICLES ===")
    current_topic = None
    for art in state.get("articles", []):
        if art["topic"] != current_topic:
            current_topic = art["topic"]
            lines.append(f"\n[Topic: {current_topic.upper()}]")
        lines.append(f"  Title       : {art['title']}")
        lines.append(f"  Source      : {art['source']}")
        lines.append(f"  Published   : {art['published_at']}")
        lines.append(f"  URL         : {art['url']}")
        if art.get("description"):
            lines.append(f"  Description : {art['description'][:200]}")
        lines.append("")

    # ── Trends ─────────────────────────────────────────────────────────────
    lines.append("\n=== TRENDING KEYWORDS (rank 1 = most trending) ===")
    for t in sorted(state.get("trends", []), key=lambda x: x["rank"]):
        related = ", ".join(t["related_queries"][:3]) if t["related_queries"] else "—"
        lines.append(f"  #{t['rank']} {t['keyword']}  |  Related: {related}")

    # ── Errors (pass through so LLM can note them) ─────────────────────────
    if state.get("errors"):
        lines.append("\n=== NOTES (data collection issues) ===")
        for err in state["errors"]:
            lines.append(f"  - {err}")

    return "\n".join(lines)


def summarize_node(state: AgentState) -> dict:
    """
    LangGraph node: calls the LLM to synthesise articles + trends
    into a single HTML digest string.

    Returns {"summary": "<html>..."}.
    """
    if not state.get("articles") and not state.get("trends"):
        logger.warning("No data to summarise — returning placeholder.")
        return {"summary": "<p>No data was collected. Please check your API keys.</p>", "errors": []}

    # Create httpx client without proxies
    http_client = httpx.Client()
    client = openai.OpenAI(
        api_key=OPENAI_API_KEY,
        http_client=http_client,
    )

    human_prompt = _build_human_prompt(state)

    logger.info("Calling LLM (%s) to generate digest...", OPENAI_MODEL)
    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": human_prompt}
            ],
            temperature=0.3,
            max_tokens=2000,
        )
        summary: str = response.choices[0].message.content
        logger.info("LLM returned %d characters.", len(summary))
        return {"summary": summary}
    except Exception as e:
        msg = f"LLM summarisation failed: {e}"
        logger.error(msg)
        return {
            "summary": f"<p><strong>Error generating digest:</strong> {e}</p>",
            "errors": [msg],
        }