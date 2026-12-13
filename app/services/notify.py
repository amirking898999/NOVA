"""Optional lead notification email. Silent no-op unless SMTP is configured."""
import logging
import smtplib
import threading
from email.message import EmailMessage

log = logging.getLogger(__name__)


def _send(config, lead):
    msg = EmailMessage()
    msg["Subject"] = f"New enquiry from {lead['name']}"
    msg["From"] = config["MAIL_FROM"] or config["LEAD_NOTIFY_EMAIL"]
    msg["To"] = config["LEAD_NOTIFY_EMAIL"]
    msg["Reply-To"] = lead["email"]
    msg.set_content(
        f"Name: {lead['name']}\nEmail: {lead['email']}\nCompany: {lead['company'] or '-'}\n"
        f"Project type: {lead['project_type'] or '-'}\nBudget: {lead['budget'] or '-'}\n\n{lead['message']}\n"
    )
    try:
        with smtplib.SMTP(config["MAIL_SERVER"], config["MAIL_PORT"], timeout=10) as smtp:
            if config["MAIL_USE_TLS"]:
                smtp.starttls()
            if config["MAIL_USERNAME"]:
                smtp.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
            smtp.send_message(msg)
    except Exception as exc:  # never log message content or credentials
        log.error("Lead notification email failed: %s", type(exc).__name__)


def notify_new_lead(app, lead):
    cfg = app.config
    if not (cfg.get("MAIL_SERVER") and cfg.get("LEAD_NOTIFY_EMAIL")):
        return
    keys = ("MAIL_SERVER", "MAIL_PORT", "MAIL_USE_TLS", "MAIL_USERNAME", "MAIL_PASSWORD", "MAIL_FROM",
            "LEAD_NOTIFY_EMAIL")
    config = {k: cfg.get(k) for k in keys}
    data = {k: getattr(lead, k) for k in ("name", "email", "company", "project_type", "budget", "message")}
    threading.Thread(target=_send, args=(config, data), daemon=True).start()
