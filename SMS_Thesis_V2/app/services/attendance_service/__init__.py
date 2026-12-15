"""Dated attendance, explicit submission, immutable amendments and scoped rates."""

from app.services.audit_service import log_audit
from app.services.attendance_service.common import (
    CORRECTION_ACTION,
    MARKS,
    MAX_ROSTER,
    ZONE,
    _details,
    _effective,
    _policy,
    _read_audit,
    _roster,
    _text,
    admin_record_scope,
    admin_session_scope,
    correction_scope,
    requested_date,
    teacher_slot_scope,
    transaction,
)
from app.services.attendance_service.corrections import (
    _correction_base,
    _owned_correction,
    apply_correction,
    correction_editor,
    correction_review,
    prepare_correction,
)
from app.services.attendance_service.sessions import (
    _mark_audit,
    _mark_payload,
    _sheet,
    admin_sheet,
    list_sessions,
    open_occurrence,
    save_attendance,
    teacher_sheet,
    teacher_week,
)
from app.services.attendance_service.summary import (
    _calculate_student_attendance,
    _summary_eligible,
    calculate_student_attendance,
    summary_scope,
)

__all__ = [
    "CORRECTION_ACTION",
    "MARKS",
    "MAX_ROSTER",
    "ZONE",
    "_calculate_student_attendance",
    "_text",
    "admin_record_scope",
    "admin_session_scope",
    "admin_sheet",
    "apply_correction",
    "calculate_student_attendance",
    "correction_editor",
    "correction_review",
    "correction_scope",
    "list_sessions",
    "open_occurrence",
    "prepare_correction",
    "requested_date",
    "save_attendance",
    "summary_scope",
    "teacher_sheet",
    "teacher_slot_scope",
    "teacher_week",
    "transaction",
]
