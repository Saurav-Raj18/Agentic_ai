"""
tools/email_sender.py
──────────────────────
LangGraph node: wraps the LLM-generated HTML digest in a beautiful
email template and sends it via Gmail SMTP.

Key points:
  • Uses Python's built-in smtplib — no extra library needed.
  • The HTML is wrapped in templates/email_template.html via Jinja2.
  • Both HTML and plain-text alternatives are sent (MIMEMultipart).
  • Article links are preserved because the LLM wrote them as <a href="...">.
"""
from __future__ import annotations
import logging
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Template

from config.settings import (
    SENDER_EMAIL, SENDER_PASSWORD, RECIPIENT_EMAIL,
    SMTP_HOST, SMTP_PORT, NEWS_TOPICS,
)
from agents.state import AgentState

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Load the HTML template once at import time
_TEMPLATE_PATH = Path(__file__).parent.parent / "templates" / "email_template.html"
_TEMPLATE: Template = Template(_TEMPLATE_PATH.read_text())


def _build_plain_text(state: "AgentState") -> str:
    """Minimal plain-text fallback for email clients that don't render HTML."""
    lines = [
        "Daily News & Trends Digest",
        f"Date: {datetime.now().strftime('%A, %B %d %Y')}",
        "=" * 50,
        "",
        "See the HTML version of this email for the full digest with links.",
        "",
        "─── ARTICLES ───────────────────────────────────",
    ]
    for art in state.get("articles", []):
        lines.append(f"\n[{art['topic'].upper()}] {art['title']}")
        lines.append(f"  Source: {art['source']}")
        lines.append(f"  URL:    {art['url']}")
        if art.get("description"):
            lines.append(f"  {art['description'][:200]}")

    lines.append("\n─── TRENDING ───────────────────────────────────")
    for t in sorted(state.get("trends", []), key=lambda x: x["rank"]):
        related = ", ".join(t["related_queries"][:3]) if t["related_queries"] else "—"
        lines.append(f"  #{t['rank']} {t['keyword']} | Related: {related}")

    return "\n".join(lines)


def send_email_node(state: AgentState) -> dict:
    """
    LangGraph node: builds and sends the digest email.

    Returns {"email_sent": True/False, "errors": [...]}.
    """
    summary_html: str = state.get("summary", "<p>No digest available.</p>")
    date_str = datetime.now().strftime("%A, %B %d, %Y")
    topics_str = ", ".join(state.get("topics", NEWS_TOPICS))

    # ── Render the full HTML email ─────────────────────────────────────────
    html_body = _TEMPLATE.render(
        date=date_str,
        summary_html=summary_html,
        topics=topics_str,
    )

    # ── Build MIME message ─────────────────────────────────────────────────
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"📰 Your Daily News Digest — {date_str}"
    msg["From"]    = SENDER_EMAIL
    msg["To"]      = RECIPIENT_EMAIL

    plain_text = _build_plain_text(state)
    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    # ── Send via SMTP ──────────────────────────────────────────────────────
    logger.info("Connecting to %s:%d...", SMTP_HOST, SMTP_PORT)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, RECIPIENT_EMAIL, msg.as_string())
        logger.info("Email sent successfully to %s", RECIPIENT_EMAIL)
        return {"email_sent": True}
    except Exception as e:
        msg_err = f"Email sending failed: {e}"
        logger.error(msg_err)
        return {"email_sent": False, "errors": [msg_err]}