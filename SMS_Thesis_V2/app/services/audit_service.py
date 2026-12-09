"""Allowlisted mutation audit added to the caller's transaction; never commits."""

import hashlib
import hmac
import ipaddress
import json
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from flask import current_app, g, has_request_context, request
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import AuditLog, User

# Extend deliberately alongside each service. Unknown targets/fields fail closed.
AUDIT_FIELDS = {
    "users": {"user_code", "role", "is_active", "must_change_password", "deleted_at"},
    "grade_levels": {"code", "name_kh", "name_en", "ordinal", "education_level"},
    "curricula": {"grade_level_id", "stream", "curriculum_version", "effective_date"},
    "academic_years": {
        "code",
        "name",
        "start_date",
        "end_exclusive",
        "is_current",
        "status",
    },
    "terms": {
        "academic_year_id",
        "code",
        "name",
        "program_type",
        "start_date",
        "end_exclusive",
        "status",
    },
    "grading_policies": {
        "term_id",
        "policy_version",
        "status",
        "is_demo",
        "thresholds",
        "pass_threshold",
        "attendance_warning_threshold",
        "attendance_rules",
        "missing_score_rule",
        "rounding_rule",
        "tie_rule",
        "cohort_rule",
    },
    "course_programs": {"code", "program_version", "name_kh", "name_en", "is_demo"},
}
FORBIDDEN = {
    "password",
    "password_hash",
    "credential_fingerprint",
    "temporary_password",
    "secret",
    "mfa_secret",
    "encrypted_mfa_secret",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "cookie",
    "csrf_token",
    "totp",
    "totp_code",
    "mfa_code",
    "recovery_code",
    "activation_token",
    "reset_token",
    "token_digest",
    "session_token",
    "connection_string",
    "database_url",
    "secret_key",
    "encryption_key",
    "api_key",
}


def _safe_json(value, depth=0):
    if depth > 8:
        raise ValueError("Audit payload too deeply nested")
    if isinstance(value, dict):
        if len(value) > 100 or any(
            not isinstance(k, str) or k.casefold().replace("-", "_") in FORBIDDEN
            for k in value
        ):
            raise ValueError("Secret or invalid key rejected from audit payload")
        return {k: _safe_json(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        if len(value) > 100:
            raise ValueError("Audit payload too large")
        return [_safe_json(v, depth + 1) for v in value]
    if isinstance(value, datetime):
        if value.utcoffset() is None:
            raise ValueError("Audit timestamps must be timezone-aware")
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Audit decimal must be finite")
        return str(value)
    if isinstance(value, (date, UUID)):
        return str(value)
    if isinstance(value, time):
        if value.tzinfo is not None:
            raise ValueError("Audit lesson times must be local wall-clock times")
        return value.isoformat()
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise ValueError("Unsupported audit value")


def fingerprint(value, purpose):
    """Keyed, purpose-separated fingerprints. Neither token nor UA is logged."""
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, (purpose + "\0" + value).encode(), hashlib.sha256).hexdigest()


def request_source():
    if not has_request_context():
        return {"channel": "service"}
    try:
        address = str(ipaddress.ip_address(request.remote_addr or ""))
    except ValueError:
        address = None
    return {
        "channel": "http",
        "remote_addr": address,
        "user_agent_fingerprint": fingerprint(
            request.headers.get("User-Agent", ""), "ua"
        ),
        "endpoint": request.endpoint,
        "method": request.method,
    }


def correlation_id():
    if not has_request_context():
        return uuid4()
    if not hasattr(g, "sms_request_id"):
        g.sms_request_id = uuid4()
    return g.sms_request_id


def append_audit(
    session,
    *,
    actor_user_id,
    action,
    target_type,
    target_id,
    before_data=None,
    after_data=None,
    reason,
    request_id,
    source="seed-initial",
):
    if (
        target_type not in AUDIT_FIELDS
        or source != "seed-initial"
        or action != "seed.created"
    ):
        raise ValueError("Unreviewed audit target, source or action")
    for payload in (before_data, after_data):
        if payload is not None and (
            not isinstance(payload, dict) or set(payload) - AUDIT_FIELDS[target_type]
        ):
            raise ValueError("Unreviewed audit field")
    row = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        before_data=_safe_json(before_data),
        after_data=_safe_json(after_data),
        reason=reason,
        request_id=request_id,
        source_context={"channel": "cli", "command": source},
    )
    session.add(row)
    return row


# Extend only with reviewed service fields. No whole profile/ORM serialization.
AUDIT_FIELDS.update(
    {
        "admin_actions": {"kind"},
        "import_jobs": {"kind", "row_count", "status"},
        "audit_logs": set(),
        "auth_sessions": {"reason_code", "endpoint", "method", "phase"},
        "student_profiles": {"student_code", "is_active", "status"},
        "guardian_links": {
            "guardian_id",
            "student_id",
            "status",
            "verified_by",
            "verified_at",
            "revoked_at",
        },
        "attendance_records": {"attendance_session_id", "enrollment_id", "status"},
        "student_scores": {
            "gradebook_id",
            "assessment_id",
            "student_id",
            "enrollment_id",
            "status",
            "score",
        },
    }
)
SECURITY_ACTIONS = frozenset(
    {
        "AUTHORIZATION_DENIED",
        "SESSION_HIJACK_DETECTED",
        "SESSION_EXPIRED",
        "SESSION_REVOKED",
        "STEP_UP_REQUIRED",
    }
)
AUDIT_FIELDS.update(
    {
        "grade_levels": AUDIT_FIELDS["grade_levels"] | {"is_active", "deleted_at"},
        "curricula": AUDIT_FIELDS["curricula"] | {"is_active", "deleted_at"},
        "academic_years": AUDIT_FIELDS["academic_years"] | {"status"},
        "terms": AUDIT_FIELDS["terms"] | {"status"},
        "subjects": {"code", "name_kh", "name_en", "is_active", "deleted_at"},
        "classrooms": {
            "room_code",
            "label",
            "building",
            "capacity",
            "is_active",
            "deleted_at",
        },
        "class_sections": {
            "code",
            "name_kh",
            "name_en",
            "term_id",
            "curriculum_id",
            "homeroom_teacher_id",
            "default_room_id",
            "max_students",
            "status",
        },
        "curriculum_subjects": {"curriculum_id", "subject_id", "is_required"},
        "student_profiles": {"student_code", "user_id", "is_active", "status"},
        "teacher_profiles": {"teacher_code", "user_id", "is_active"},
        "guardian_profiles": {"guardian_code", "user_id", "is_active"},
        "guardian_links": {
            "guardian_id",
            "student_id",
            "status",
            "verified_by",
            "verified_at",
            "revoked_at",
        },
        "enrollments": {
            "student_id",
            "class_section_id",
            "start_date",
            "end_exclusive",
            "status",
            "created_by",
        },
        "teaching_assignments": {
            "teacher_id",
            "class_section_id",
            "curriculum_subject_id",
            "start_date",
            "end_exclusive",
            "status",
        },
        "timetable_slots": {
            "teaching_assignment_id",
            "replaces_slot_id",
            "classroom_id",
            "weekday",
            "start_time",
            "end_time",
            "start_date",
            "end_exclusive",
            "status",
        },
        "attendance_sessions": {
            "timetable_slot_id",
            "grading_policy_id",
            "local_date",
            "scheduled_end_at",
            "status",
            "submitted_by",
            "submitted_at",
        },
        "attendance_records": {
            "attendance_session_id",
            "enrollment_id",
            "status",
            "has_remark",
            "correction_id",
        },
        "correction_requests": {
            "term_id",
            "target_table",
            "target_id",
            "previous_correction_id",
            "expected_record_version",
            "expected_session_version",
            "status",
            "initiator_id",
            "reviewer_id",
            "reviewed_at",
        },
    }
)
AUDIT_FIELDS["terms"].add("grading_policy_id")
AUDIT_FIELDS["grading_policies"].update({"approved_by", "frozen_at"})
AUDIT_FIELDS["student_scores"].update({"correction_id", "recorded_by", "recorded_at"})
AUDIT_FIELDS["correction_requests"].update(
    {"target_score_id", "expected_gradebook_version"}
)
AUDIT_FIELDS.update(
    {
        "policy_subjects": {
            "grading_policy_id",
            "curriculum_subject_id",
            "coefficient",
            "is_required",
        },
        "assessments": {
            "policy_subject_id",
            "code",
            "kind",
            "name",
            "local_date",
            "max_score",
            "weight",
        },
        "gradebooks": {
            "teaching_assignment_id",
            "grading_policy_id",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
        },
    }
)
AUDIT_FIELDS.update(
    {
        "result_publications": {
            "term_id",
            "revision",
            "status",
            "student_count",
            "source_digest",
        },
        "term_results": {
            "publication_id",
            "student_id",
            "format",
            "count",
            "release_status",
        },
    }
)
AUDIT_FIELDS["terms"].add("current_publication_id")

DOMAIN_ACTIONS = frozenset(
    {
        "CREATE",
        "UPDATE",
        "DEACTIVATE",
        "READ",
        "LOGIN_SUCCESS",
        "LOGIN_FAILED",
        "USER_CREATED",
        "USER_UPDATED",
        "USER_PASSWORD_RESET",
        "ADMIN_ACTION_PREPARED",
        "BULK_IMPORT_EXECUTED",
        "GRADE_OVERRIDE",
        "RESULTS_PUBLISHED",
        "REPORT_CARD_DOWNLOADED",
        "LOGOUT",
        "PASSWORD_CHANGED",
        "PASSWORD_CHANGE_FAILED",
        "MFA_SETUP_STARTED",
        "MFA_ENABLED",
        "MFA_VERIFIED",
        "MFA_FAILED",
        "STEP_UP_VERIFIED",
        "STEP_UP_FAILED",
    }
)


def log_audit(
    actor_id,
    action,
    target_table,
    target_id,
    old_data=None,
    new_data=None,
    *,
    session=None,
    reason="Reviewed application action",
    request_id=None,
):
    """Append to the domain transaction. The service, never this helper, commits.

    HTTP source metadata is automatic and minimized. A standalone denied attempt
    uses record_security_event instead, since a failed domain transaction rolls back.
    """
    if (
        action not in DOMAIN_ACTIONS | SECURITY_ACTIONS
        or target_table not in AUDIT_FIELDS
    ):
        raise ValueError("Unreviewed audit action or target")
    for payload in (old_data, new_data):
        if payload is not None and (
            not isinstance(payload, dict) or set(payload) - AUDIT_FIELDS[target_table]
        ):
            raise ValueError("Unreviewed audit field")
    before, after = _safe_json(old_data), _safe_json(new_data)
    if len(json.dumps([before, after], ensure_ascii=False)) > 8192:
        raise ValueError("Audit payload too large")
    row = AuditLog(
        actor_user_id=actor_id,
        action=action,
        target_type=target_table,
        target_id=None if target_id is None else str(target_id),
        before_data=before,
        after_data=after,
        reason=reason,
        request_id=request_id or correlation_id(),
        source_context=request_source(),
    )
    (session if session is not None else db.session).add(row)
    return row


def append_security_event(
    audit_session, action, *, actor_id=None, session_id=None, reason_code
):
    """Bounded security event in a caller-owned transaction; never commits."""
    if action not in SECURITY_ACTIONS or reason_code not in {
        "role",
        "object",
        "undeclared",
        "phase",
        "missing",
        "invalid",
        "inactive",
        "auth_version",
        "revoked",
        "idle",
        "absolute",
        "clock",
        "ua",
        "step_up",
    }:
        raise ValueError("Unreviewed security event")
    source = request_source()
    # IP is server-derived; never trust X-Forwarded-For without a reviewed proxy.
    bucket = fingerprint(source.get("remote_addr") or "local", "security-rate")
    now = datetime.now(timezone.utc)
    audit_session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": "sms:security-audit:" + bucket},
    )
    recent = audit_session.scalars(
        select(AuditLog.id)
        .where(
            AuditLog.action.in_(SECURITY_ACTIONS),
            AuditLog.created_at > now - timedelta(minutes=1),
            AuditLog.source_context["rate_bucket"].astext == bucket,
        )
        .limit(5)
    ).all()
    if len(recent) >= 5:
        return False
    # Unknown/failed identities must not create invalid actor FKs.
    actor = (
        audit_session.scalar(select(User.id).where(User.id == actor_id))
        if actor_id
        else None
    )
    event = log_audit(
        actor,
        action,
        "auth_sessions",
        session_id,
        new_data={
            "reason_code": reason_code,
            "endpoint": source.get("endpoint"),
            "method": source.get("method"),
        },
        session=audit_session,
        reason="Security control denied or challenged request",
    )
    event.source_context = source | {"rate_bucket": bucket}
    return True


def record_security_event(action, *, actor_id=None, session_id=None, reason_code):
    """Commit only a denied event; never flush or commit a caller's domain session.

    Call before domain locks or after rollback. Session invalidation instead uses
    append_security_event in its own transaction to preserve audit atomicity.
    """
    with Session(db.engine) as audit_session, audit_session.begin():
        return append_security_event(
            audit_session,
            action,
            actor_id=actor_id,
            session_id=session_id,
            reason_code=reason_code,
        )


def _viewer_payload(target_type, payload):
    """Read-time allowlist also protects against legacy/unreviewed stored JSON."""
    if payload is None:
        return None
    # The security viewer never grants a route into student grades, attendance,
    # profile details, policy data or arbitrary JSON, even to a super admin.
    allowed = {
        "users": {
            "user_code",
            "role",
            "is_active",
            "must_change_password",
            "deleted_at",
        },
        "auth_sessions": {"phase", "reason_code", "endpoint", "method"},
        "admin_actions": {"kind"},
        "audit_logs": set(),
    }
    if target_type not in allowed or not isinstance(payload, dict):
        return {"redacted": "Academic or unreviewed payload"}
    clean = {}
    for key in allowed[target_type]:
        value = payload.get(key)
        if key not in payload:
            continue
        if (
            value is None
            or type(value) in {bool, int}
            or isinstance(value, str)
            and len(value) <= 128
        ):
            clean[key] = value
    return clean


def list_audit_logs(
    *, actor_code="", action="", target_table="", date_from=None, date_to=None, page=1
):
    import re
    from datetime import time
    from zoneinfo import ZoneInfo

    from werkzeug.exceptions import BadRequest

    from app.forms.admin_super import REASONS
    from app.security.sessions import authorized_transaction

    reviewed_reasons = set(REASONS.values()) | {
        "Authentication transition or verification attempt",
        "Account directory viewed",
        "Account action prepared for fresh authentication and confirmation",
        "Security control denied or challenged request",
        "Redacted audit viewer accessed",
    }
    if (
        len(actor_code) > 40
        or len(action) > 64
        or len(target_table) > 64
        or action
        and not re.fullmatch(r"[A-Za-z0-9_.-]+", action)
        or target_table
        and not re.fullmatch(r"[a-z_]+", target_table)
        or type(page) is not int
        or not 1 <= page <= 100000
    ):
        raise BadRequest()
    query = select(AuditLog, User.user_code.label("actor_code")).outerjoin(
        User, User.id == AuditLog.actor_user_id
    )
    if actor_code:
        query = query.where(User.user_code == actor_code.strip().upper())
    if action:
        query = query.where(AuditLog.action == action)
    if target_table:
        query = query.where(AuditLog.target_type == target_table)
    if date_from and date_to and date_from > date_to:
        raise BadRequest()
    zone = ZoneInfo("Asia/Phnom_Penh")
    try:
        if date_from:
            query = query.where(
                AuditLog.created_at
                >= datetime.combine(date_from, time.min, zone).astimezone(timezone.utc)
            )
        if date_to:
            query = query.where(
                AuditLog.created_at
                < datetime.combine(
                    date_to + timedelta(days=1), time.min, zone
                ).astimezone(timezone.utc)
            )
    except (OverflowError, TypeError, ValueError):
        raise BadRequest() from None
    with authorized_transaction(
        "super_admin", object_check=lambda actor, store: True
    ) as (store, viewer):
        total = store.scalar(select(db.func.count()).select_from(query.subquery()))
        rows = store.execute(
            query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(25)
            .offset((page - 1) * 25)
        ).all()
        output = []
        for row, actor in rows:
            identity_target = row.target_type in {
                "users",
                "auth_sessions",
                "admin_actions",
                "audit_logs",
            }
            output.append(
                {
                    "id": row.id,
                    "actor_code": actor,
                    "action": row.action,
                    "target_type": row.target_type,
                    "target_id": row.target_id,
                    "created_at": row.created_at.astimezone(zone),
                    "reason": (
                        row.reason
                        if row.reason in reviewed_reasons
                        else "Unreviewed event reason restricted"
                    )
                    if identity_target
                    else "Academic event details restricted",
                    "before": json.dumps(
                        _viewer_payload(row.target_type, row.before_data),
                        ensure_ascii=False,
                        indent=2,
                    ),
                    "after": json.dumps(
                        _viewer_payload(row.target_type, row.after_data),
                        ensure_ascii=False,
                        indent=2,
                    ),
                }
            )
        log_audit(
            viewer.id,
            "READ",
            "audit_logs",
            None,
            session=store,
            reason="Redacted audit viewer accessed",
        )
        return output, total
