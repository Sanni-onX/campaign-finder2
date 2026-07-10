"""Notification channels. Each sender takes a rendered message + payload and
raises ChannelError on failure so the engine can record and retry."""
import smtplib
from email.mime.text import MIMEText

import httpx

from app.config import get_settings


class ChannelError(Exception):
    pass


def send_telegram(text: str) -> None:
    s = get_settings()
    if not (s.telegram_bot_token and s.telegram_chat_id):
        raise ChannelError("telegram not configured")
    resp = httpx.post(
        f"https://api.telegram.org/bot{s.telegram_bot_token}/sendMessage",
        json={"chat_id": s.telegram_chat_id, "text": text, "parse_mode": "HTML",
              "disable_web_page_preview": True},
        timeout=15,
    )
    if resp.status_code != 200:
        raise ChannelError(f"telegram {resp.status_code}: {resp.text[:200]}")


def send_discord(text: str) -> None:
    s = get_settings()
    if not s.discord_webhook_url:
        raise ChannelError("discord not configured")
    resp = httpx.post(s.discord_webhook_url, json={"content": text[:1900]}, timeout=15)
    if resp.status_code not in (200, 204):
        raise ChannelError(f"discord {resp.status_code}: {resp.text[:200]}")


def send_email(subject: str, body: str, to: str) -> None:
    s = get_settings()
    if not s.smtp_host:
        raise ChannelError("smtp not configured")
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = s.smtp_from
    msg["To"] = to
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as server:
            server.starttls()
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password)
            server.sendmail(s.smtp_from, [to], msg.as_string())
    except (smtplib.SMTPException, OSError) as e:
        raise ChannelError(f"smtp: {e}") from e


def send_webhook(url: str, payload: dict) -> None:
    resp = httpx.post(url, json=payload, timeout=15)
    if resp.status_code >= 400:
        raise ChannelError(f"webhook {url} -> {resp.status_code}")
