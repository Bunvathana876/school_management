"""Unit tests for attendance summary CSV export and opt-in notification service."""

from decimal import Decimal
from types import SimpleNamespace

from app.services.attendance_service import export_student_attendance_csv
from app.services.notification_service import (
    format_attendance_alert_message,
    format_result_published_message,
    send_notice,
)


def test_attendance_summary_csv_export_utf8_bom_and_formula_guard():
    sample = {
        "student_code": "STU-001",
        "name_kh": "=SUM(A1:A2)",
        "term": SimpleNamespace(code="2026-T1"),
        "subjects": [
            {
                "subject_kh": "គណិតវិទ្យា",
                "present": 18,
                "late": 1,
                "absent": 1,
                "excused": 0,
                "denominator": 20,
                "rate": Decimal("95.00"),
                "below_threshold": False,
            }
        ],
        "overall": {
            "present": 18,
            "late": 1,
            "absent": 1,
            "excused": 0,
            "denominator": 20,
            "rate": Decimal("95.00"),
            "below_threshold": False,
        },
    }
    output = export_student_attendance_csv(sample)
    assert output.startswith("\ufeff")
    lines = output.lstrip("\ufeff").splitlines()
    assert lines[0].startswith("student_code,student_name_kh,term_code,scope,")
    assert "'=SUM(A1:A2)" in lines[1]
    assert "គណិតវិទ្យា" in lines[1]
    assert ",overall,ALL,18,1,1,0,20,95.00,no" in lines[2]


def test_notification_service_disabled_by_default(monkeypatch):
    monkeypatch.delenv("SMS_TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("SMS_TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("SMS_NOTIFICATION_WEBHOOK_URL", raising=False)
    res = send_notice("Hello")
    assert res.sent is False
    assert res.channel == "disabled"


def test_notification_service_telegram_and_webhook_and_https_guard(monkeypatch):
    captured = []

    def fake_transport(url, payload, *, timeout=5.0):
        captured.append((url, payload, timeout))
        return 200, "ok"

    monkeypatch.setenv("SMS_TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("SMS_TELEGRAM_CHAT_ID", "-100999")
    msg = format_result_published_message(term_code="2026-T1", revision=1, student_count=25)
    assert "2026-T1" in msg and "សេចក្តីជូនដំណឹង" in msg
    res = send_notice(msg, transport=fake_transport)
    assert res.sent is True and res.channel == "telegram"
    assert captured[0][0] == "https://api.telegram.org/bot123:abc/sendMessage"
    assert captured[0][1]["chat_id"] == "-100999"

    # Switch to webhook: reject plain http://, accept https://
    monkeypatch.delenv("SMS_TELEGRAM_BOT_TOKEN")
    monkeypatch.delenv("SMS_TELEGRAM_CHAT_ID")
    monkeypatch.setenv("SMS_NOTIFICATION_WEBHOOK_URL", "http://insecure.example/hook")
    bad = send_notice("test", transport=fake_transport)
    assert bad.sent is False and "https://" in bad.detail

    monkeypatch.setenv("SMS_NOTIFICATION_WEBHOOK_URL", "https://hooks.school.example/notify")
    alert = format_attendance_alert_message(
        student_code="STU-001", lesson_date="2026-12-15", status="absent"
    )
    assert "STU-001" in alert and "វត្តមាន" in alert
    ok = send_notice(alert, event="attendance.alert", transport=fake_transport)
    assert ok.sent is True and ok.channel == "webhook"
    assert captured[-1][1]["event"] == "attendance.alert"
