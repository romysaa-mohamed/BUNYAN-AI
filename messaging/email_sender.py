"""Email to engineers and admins, through any SMTP server.

Environment (all optional; with no SMTP host the mail is NOT sent, it is written to data/outbox/ as a
.eml file and logged as "dry_run", which is also what the tests use):
    BUNYAN_SMTP_HOST, BUNYAN_SMTP_PORT (587), BUNYAN_SMTP_USER, BUNYAN_SMTP_PASSWORD,
    BUNYAN_SMTP_FROM (defaults to the user), BUNYAN_SMTP_SECURITY = starttls | ssl (starttls),
    BUNYAN_APP_URL (a link added to the message).
For Gmail use an App Password, not the account password. Delivery is best effort: email is a convenience
on top of in-app notifications, not a guaranteed alarm channel.
"""
import os
import re
import smtplib
import ssl
import uuid
from datetime import timedelta
from email.message import EmailMessage

from sqlalchemy import select

import config
from database.db import session_scope
from database.models import EmailLog, now

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
DEDUPE_HOURS = 6


def valid_email(text):
    return bool(text) and len(text) <= 150 and bool(EMAIL_RE.fullmatch(text.strip()))


def settings():
    return {"host": os.getenv("BUNYAN_SMTP_HOST", ""), "port": int(os.getenv("BUNYAN_SMTP_PORT", "587")),
            "user": os.getenv("BUNYAN_SMTP_USER", ""), "password": os.getenv("BUNYAN_SMTP_PASSWORD", ""),
            "sender": os.getenv("BUNYAN_SMTP_FROM") or os.getenv("BUNYAN_SMTP_USER", "bunyan@localhost"),
            "security": os.getenv("BUNYAN_SMTP_SECURITY", "starttls").lower(),
            "app_url": os.getenv("BUNYAN_APP_URL", "")}


def configured():
    return bool(settings()["host"])


def _clean(text, limit):
    return re.sub(r"[\r\n]+", " ", text).strip()[:limit]


def _build(to, subject, body, cfg):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = _clean(cfg["sender"], 150), to, _clean(subject, 150)
    footer = f"\n\n{config.DISCLAIMER}" + (f"\n{cfg['app_url']}" if cfg["app_url"] else "")
    msg.set_content(body + footer)
    return msg


def _deliver(msg, cfg):
    if not cfg["host"]:
        out = config.DATA_DIR / "outbox"
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{uuid.uuid4().hex}.eml").write_bytes(bytes(msg))
        return "dry_run", ""
    try:
        if cfg["security"] == "ssl":
            server = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=15, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=15)
        with server:
            if cfg["security"] != "ssl":
                server.starttls(context=ssl.create_default_context())
            if cfg["user"]:
                server.login(cfg["user"], cfg["password"])
            server.send_message(msg)
        return "sent", ""
    except Exception as exc:                      # network, auth, refused recipient ...
        return "failed", f"{type(exc).__name__}: {exc}"[:250]


def send(user_id, to, subject, body, dedupe=True):
    """Send one email and log it. Returns the status: sent | dry_run | failed | skipped_duplicate | invalid."""
    if not valid_email(to or ""):
        return "invalid"
    to = to.strip()
    with session_scope() as s:
        if dedupe and s.scalar(select(EmailLog.id).where(
                EmailLog.user_id == user_id, EmailLog.body == body[:1000], EmailLog.status != "failed",
                EmailLog.created_at >= now() - timedelta(hours=DEDUPE_HOURS))):
            return "skipped_duplicate"
    cfg = settings()
    status, error = _deliver(_build(to, subject, body, cfg), cfg)
    with session_scope() as s:
        s.add(EmailLog(user_id=user_id, to_address=to, subject=_clean(subject, 150), body=body[:1000],
                       status=status, error=error))
    return status
