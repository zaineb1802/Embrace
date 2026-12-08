"""Caregiver alert delivery: in-app (always stored), email (SMTP), SMS (Twilio REST), webhook.

Every channel reports one of: sent | failed | not_configured | disabled. Missing providers are
reported explicitly, never silently treated as sent. Child message text is never sent out:
notifications contain only the level, categories and a link-free instruction to open the app.
"""
from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import List

import httpx

from ..config import get_settings
from ..models import ChildProfile, NotificationSettings, SafetyAlert

log = logging.getLogger("embrace.notify")
LEVELS = {"concern": 1, "urgent": 2}


def _summary(alert: SafetyAlert, child: ChildProfile) -> tuple[str, str]:
    cats = ", ".join(c.replace("_", " ") for c in alert.categories) or "safety"
    subject = f"[Embrace] {alert.level.upper()} safety alert for {child.nickname}"
    body = (
        f"Embrace detected a possible {cats} concern ({alert.level}) for {child.nickname}.\n"
        f"Please check on the child now and open the Embrace caregiver area for details.\n"
        f"This is an automated, non-diagnostic alert and can be a false alarm."
    )
    return subject, body


def _send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
        if s.smtp_starttls:
            smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(msg)


async def _send_sms(to: str, body: str) -> None:
    s = get_settings()
    url = f"https://api.twilio.com/2010-04-01/Accounts/{s.twilio_account_sid}/Messages.json"
    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.post(url, data={"From": s.twilio_from_number, "To": to, "Body": body[:300]},
                         auth=(s.twilio_account_sid, s.twilio_auth_token))
    if r.status_code >= 300:
        raise RuntimeError(f"twilio HTTP {r.status_code}")


async def _send_webhook(url: str, payload: dict) -> None:
    async with httpx.AsyncClient(timeout=get_settings().webhook_timeout_seconds) as c:
        r = await c.post(url, json=payload)
    if r.status_code >= 300:
        raise RuntimeError(f"webhook HTTP {r.status_code}")


async def deliver(alert: SafetyAlert, child: ChildProfile, prefs: NotificationSettings | None) -> List[dict]:
    s = get_settings()
    out: List[dict] = [{"channel": "in_app", "status": "sent"}]
    if prefs is None:
        return out + [{"channel": c, "status": "disabled"} for c in ("email", "sms", "webhook")]
    if LEVELS.get(alert.level, 0) < LEVELS.get(prefs.min_level, 1):
        return out + [{"channel": c, "status": "below_min_level"} for c in ("email", "sms", "webhook")]
    subject, body = _summary(alert, child)

    async def run(channel: str, enabled: bool, configured: bool, target: str, fn):
        if not enabled:
            return {"channel": channel, "status": "disabled"}
        if not configured or not target:
            return {"channel": channel, "status": "not_configured",
                    "detail": "provider credentials missing on server" if not configured else "no destination set"}
        try:
            await fn()
            return {"channel": channel, "status": "sent"}
        except Exception as e:  # report, never raise: the child-facing safety reply must not fail
            log.warning("notification failed", extra={"channel": channel, "error": type(e).__name__})
            return {"channel": channel, "status": "failed", "detail": type(e).__name__}

    tasks = [
        run("email", prefs.email_enabled, s.smtp_configured, prefs.email_address,
            lambda: asyncio.to_thread(_send_email, prefs.email_address, subject, body)),
        run("sms", prefs.sms_enabled, s.twilio_configured, prefs.sms_number, lambda: _send_sms(prefs.sms_number, body)),
        run("webhook", prefs.webhook_enabled, True, prefs.webhook_url,
            lambda: _send_webhook(prefs.webhook_url, {"type": "embrace.safety_alert", "alert_id": alert.id, "level": alert.level,
                                                      "categories": alert.categories, "child": child.nickname,
                                                      "created_at": alert.created_at.isoformat() if alert.created_at else None,
                                                      "title": subject, "message": body})),
    ]
    out += await asyncio.gather(*tasks)
    if prefs.notify_trusted_contacts_sms:
        for contact in child.trusted_contacts or []:
            phone = (contact or {}).get("phone", "")
            if contact.get("notify") and phone:
                out.append(await run(f"sms_contact:{contact.get('name', '')[:20]}", True, s.twilio_configured, phone,
                                     lambda p=phone: _send_sms(p, body)))
    return out
