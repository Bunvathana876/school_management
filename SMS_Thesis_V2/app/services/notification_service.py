"""Opt-in, zero-PII school notification delivery (Telegram Bot or HTTPS webhook).

Disabled by default unless explicitly configured via environment variables:
  - SMS_TELEGRAM_BOT_TOKEN + SMS_TELEGRAM_CHAT_ID  (Telegram Bot API)
  - SMS_NOTIFICATION_WEBHOOK_URL                   (HTTPS JSON webhook)

Never raises on delivery failure so core academic transactions cannot be blocked
by external network outages. Only non-PII bilingual summaries (codes, dates,
counts) should be sent through external chat channels.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class NotificationResult:
    sent: bool
    channel: str
    detail: str


def format_result_published_message(*, term_code: str, revision: int, student_count: int) -> str:
    """Build a bilingual (English + Khmer) non-PII term publication notice."""
    return (
        f"School Notice · Term {term_code} results published (Revision {revision}, {student_count} students). "
        f"Sign in to the school portal to view your report card.\n"
        f"សេចក្តីជូនដំណឹង · លទ្ធផលសិក្សាវគ្គ {term_code} ត្រូវបានផ្សព្វផ្សាយហើយ "
        f"(កំណែ {revision})។ សូមចូលប្រព័ន្ធសាលាដើម្បីពិនិត្យមើលសៀវភៅតាមដានការសិក្សា។"
    )


def format_attendance_alert_message(*, student_code: str, lesson_date: str, status: str) -> str:
    """Build a bilingual non-PII attendance alert using student code only."""
    return (
        f"Attendance Notice · Student {student_code} was marked {status} on {lesson_date}.\n"
        f"សេចក្តីជូនដំណឹងវត្តមាន · សិស្សលេខកូដ {student_code} ត្រូវបានកត់ត្រា ({status}) នៅថ្ងៃទី {lesson_date}។"
    )


def _post_json(url: str, payload: dict, *, timeout: float = 5.0) -> tuple[int, str]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read(256).decode("utf-8", errors="replace")


def send_notice(
    text: str,
    *,
    event: str = "school.notice",
    timeout: float = 5.0,
    transport=_post_json,
) -> NotificationResult:
    """Deliver a short notice via Telegram or an HTTPS webhook if configured."""
    clean = (text or "").strip()
    if not clean:
        return NotificationResult(sent=False, channel="none", detail="Empty message")

    bot_token = os.environ.get("SMS_TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("SMS_TELEGRAM_CHAT_ID", "").strip()
    if bot_token and chat_id:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        try:
            status, _ = transport(
                url,
                {"chat_id": chat_id, "text": clean, "disable_web_page_preview": True},
                timeout=timeout,
            )
            return NotificationResult(
                sent=200 <= status < 300,
                channel="telegram",
                detail=f"HTTP {status}",
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return NotificationResult(sent=False, channel="telegram", detail=str(exc))

    webhook = os.environ.get("SMS_NOTIFICATION_WEBHOOK_URL", "").strip()
    if webhook:
        parsed = urlparse(webhook)
        if parsed.scheme != "https" or not parsed.netloc:
            return NotificationResult(
                sent=False,
                channel="webhook",
                detail="Webhook URL must use https://",
            )
        try:
            status, _ = transport(
                webhook,
                {"event": event, "message": clean},
                timeout=timeout,
            )
            return NotificationResult(
                sent=200 <= status < 300,
                channel="webhook",
                detail=f"HTTP {status}",
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return NotificationResult(sent=False, channel="webhook", detail=str(exc))

    return NotificationResult(sent=False, channel="disabled", detail="No notification channel configured")
