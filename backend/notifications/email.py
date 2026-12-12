"""Run-complete email alerts; never break a run if email is unavailable."""

import html
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import log


def build_run_email(
    run_id: str,
    stars: list[str],
    candidates: list[dict],
    min_conf: int,
) -> tuple[str, str]:
    """Return (subject, html_body)."""
    strong = [
        candidate
        for candidate in candidates
        if candidate.get("verdict") == "PC"
        and (candidate.get("confidence") or 0) >= min_conf
    ]
    subject = (
        f"NIMESHA: run complete, "
        f"{len(candidates)} candidate(s)"
    )
    if strong:
        subject += (
            f", {len(strong)} strong planet candidate(s)"
        )

    rows = "".join(
        "<tr>"
        f"<td>{html.escape(str(candidate.get('star_id')))}</td>"
        f"<td>{candidate.get('period_days', 0):.3f} d</td>"
        f"<td>{(candidate.get('rp_earth') or 0):.2f} R&#8853;</td>"
        f"<td><b>{html.escape(str(candidate.get('verdict')))}</b></td>"
        f"<td>{candidate.get('confidence')}</td>"
        f"<td>{html.escape(str(candidate.get('explanation') or ''))}</td>"
        "</tr>"
        for candidate in candidates
    )
    body = (
        "<div style='font-family:Arial,sans-serif'>"
        "<h2>NIMESHA run complete</h2>"
        f"<p>Stars: {html.escape(', '.join(stars))}<br>"
        f"Run: {html.escape(run_id)}</p>"
        "<table border='1' cellpadding='6' cellspacing='0' "
        "style='border-collapse:collapse'>"
        "<tr><th>Star</th><th>Period</th><th>Radius</th>"
        "<th>Verdict</th><th>Confidence</th>"
        "<th>Explanation</th></tr>"
        f"{rows or '<tr><td colspan=6>No candidates above threshold</td></tr>'}"
        "</table>"
        "<p style='color:#666'>Automated alert from NIMESHA. "
        "Please review candidates in Drishti before acting.</p>"
        "</div>"
    )
    return subject, body


def send_email(subject: str, html_body: str) -> bool:
    settings = get_settings()
    if not (
        settings.smtp_host
        and settings.smtp_user
        and settings.smtp_password
        and settings.alert_email_to
    ):
        log.info("email_skipped_not_configured")
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_user
    message["To"] = settings.alert_email_to
    message.set_content(
        "This alert needs an HTML-capable email client."
    )
    message.add_alternative(html_body, subtype="html")
    try:
        with smtplib.SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=15,
        ) as server:
            server.starttls(
                context=ssl.create_default_context()
            )
            server.login(
                settings.smtp_user,
                settings.smtp_password,
            )
            server.send_message(message)
        log.info(
            "email_sent",
            to=settings.alert_email_to,
            subject=subject,
        )
        return True
    except Exception as exc:
        log.warning("email_failed", error=str(exc))
        return False
