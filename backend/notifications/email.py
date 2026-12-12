"""Run-complete email alerts. If SMTP isn't configured, log and skip: never break a run."""

import html
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import log


def build_run_email(
    run_id: str, stars: list[str], candidates: list[dict], min_conf: int
) -> tuple[str, str]:
    """Return (subject, html_body). Pure function: easy to test."""
    strong = [
        c for c in candidates if c.get("verdict") == "PC" and (c.get("confidence") or 0) >= min_conf
    ]
    subject = f"NIMESHA: run complete, {len(candidates)} candidate(s)"
    if strong:
        subject += f", {len(strong)} strong planet candidate(s)"

    rows = "".join(
        "<tr>"
        f"<td>{html.escape(str(c.get('star_id')))}</td>"
        f"<td>{c.get('period_days', 0):.3f} d</td>"
        f"<td>{(c.get('rp_earth') or 0):.2f} R&#8853;</td>"
        f"<td><b>{html.escape(str(c.get('verdict')))}</b></td>"
        f"<td>{c.get('confidence')}</td>"
        f"<td>{html.escape(str(c.get('explanation') or ''))}</td>"
        "</tr>"
        for c in candidates
    )
    body = (
        "<div style='font-family:Arial,sans-serif'>"
        "<h2>NIMESHA run complete</h2>"
        f"<p>Stars: {html.escape(', '.join(stars))}<br>Run: {html.escape(run_id)}</p>"
        "<table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse'>"
        "<tr><th>Star</th><th>Period</th><th>Radius</th><th>Verdict</th><th>Confidence</th><th>Explanation</th></tr>"
        f"{rows or '<tr><td colspan=6>No candidates above threshold</td></tr>'}</table>"
        "<p style='color:#666'>Automated alert from NIMESHA. "
        "Please review candidates in Drishti before acting.</p>"
        "</div>"
    )
    return subject, body


def send_email(subject: str, html_body: str) -> bool:
    s = get_settings()
    if not (s.smtp_host and s.smtp_user and s.smtp_password and s.alert_email_to):
        log.info("email_skipped_not_configured")
        return False
    message = EmailMessage()
    message["Subject"], message["From"], message["To"] = subject, s.smtp_user, s.alert_email_to
    message.set_content("This alert needs an HTML-capable email client.")
    message.add_alternative(html_body, subtype="html")
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(s.smtp_user, s.smtp_password)
            server.send_message(message)
        log.info("email_sent", to=s.alert_email_to, subject=subject)
        return True
    except Exception as exc:
        log.warning("email_failed", error=str(exc))
        return False
