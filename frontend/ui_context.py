"""Read-only Jinja template context helpers for role navigation and live dashboard metrics."""

from __future__ import annotations

from flask import g, has_request_context, request, url_for
from flask_login import current_user
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

ROLE_LABELS = {
    "super_admin": ("Super Admin", "អ្នកគ្រប់គ្រងប្រព័ន្ធជាន់ខ្ពស់"),
    "academic_admin": ("Academic Admin", "អ្នកគ្រប់គ្រងសិក្សាធិការ"),
    "teacher": ("Teacher", "គ្រូបង្រៀន"),
    "student": ("Student", "សិស្ស"),
    "parent": ("Parent / Guardian", "មាតាបិតា / អាណាព្យាបាល"),
}


def _is_active(endpoint_prefix: str | tuple[str, ...], resource: str | None = None) -> bool:
    current = request.endpoint or ""
    args = request.view_args or {}
    if resource is not None:
        return current in {"admin_academic.directory", "admin_academic.editor"} and args.get("resource") == resource
    if isinstance(endpoint_prefix, tuple):
        return any(current == item or current.startswith(item) for item in endpoint_prefix)
    return current == endpoint_prefix


def build_role_navigation(role: str) -> list[dict]:
    """Return grouped sidebar navigation entries strictly matching the authenticated role."""
    if role == "super_admin":
        return [
            {
                "group": "Administration",
                "items": [
                    {
                        "label": "Dashboard",
                        "label_kh": "ផ្ទាំងគ្រប់គ្រង",
                        "href": url_for("admin_super.dashboard"),
                        "icon": "grid",
                        "active": _is_active("admin_super.dashboard"),
                    },
                    {
                        "label": "User Accounts",
                        "label_kh": "គណនីអ្នកប្រើប្រាស់",
                        "href": url_for("admin_super.users"),
                        "icon": "users",
                        "active": _is_active(
                            (
                                "admin_super.users",
                                "admin_super.edit_user",
                                "admin_super.reset_password",
                                "admin_super.confirm_action",
                            )
                        ),
                    },
                    {
                        "label": "Create User",
                        "label_kh": "បង្កើតគណនីថ្មី",
                        "href": url_for("admin_super.create_user"),
                        "icon": "user-plus",
                        "active": _is_active("admin_super.create_user"),
                    },
                    {
                        "label": "Audit Logs",
                        "label_kh": "កំណត់ហេតុសវនកម្ម",
                        "href": url_for("admin_super.audit_logs"),
                        "icon": "shield",
                        "active": _is_active("admin_super.audit_logs"),
                    },
                ],
            }
        ]

    if role == "academic_admin":
        args = request.view_args or {}
        return [
            {
                "group": "Workspace",
                "items": [
                    {
                        "label": "Dashboard",
                        "label_kh": "ផ្ទាំងទិដ្ឋភាពរួម",
                        "href": url_for("admin_academic.dashboard"),
                        "icon": "grid",
                        "active": _is_active("admin_academic.dashboard"),
                    },
                    {
                        "label": "Class Sections",
                        "label_kh": "ថ្នាក់រៀន",
                        "href": url_for("admin_academic.directory", resource="classes"),
                        "icon": "layers",
                        "active": _is_active((), resource="classes")
                        or _is_active(
                            (
                                "admin_academic.class_detail",
                                "admin_academic.enroll",
                                "admin_academic.transfer",
                            )
                        ),
                    },
                    {
                        "label": "Guardian Access",
                        "label_kh": "សិទ្ធិមាតាបិតា",
                        "href": url_for("admin_academic.parent_links"),
                        "icon": "users",
                        "active": _is_active(
                            (
                                "admin_academic.parent_links",
                                "admin_academic.create_link",
                                "admin_academic.confirm_link",
                                "admin_academic.review_imported_link",
                            )
                        ),
                    },
                    {
                        "label": "CSV Onboarding",
                        "label_kh": "នាំចូលទិន្នន័យ CSV",
                        "href": url_for("admin_academic.import_upload"),
                        "icon": "upload",
                        "active": _is_active(("admin_academic.import_upload", "admin_academic.import_preview")),
                    },
                ],
            },
            {
                "group": "Scheduling & Attendance",
                "items": [
                    {
                        "label": "Teaching Assignments",
                        "label_kh": "ការចាត់តាំងគ្រូបង្រៀន",
                        "href": url_for("admin_academic.assignments"),
                        "icon": "briefcase",
                        "active": _is_active(("admin_academic.assignments", "admin_academic.assignment_new")),
                    },
                    {
                        "label": "Timetable",
                        "label_kh": "កាលវិភាគសិក្សា",
                        "href": url_for("admin_academic.timetable"),
                        "icon": "calendar",
                        "active": _is_active(
                            (
                                "admin_academic.timetable",
                                "admin_academic.timetable_editor",
                                "admin_academic.timetable_end",
                            )
                        ),
                    },
                    {
                        "label": "Attendance Review",
                        "label_kh": "ពិនិត្យវត្តមានសិស្ស",
                        "href": url_for("admin_academic.attendance_directory"),
                        "icon": "check-square",
                        "active": _is_active(
                            (
                                "admin_academic.attendance_directory",
                                "admin_academic.attendance_detail",
                                "admin_academic.attendance_correction",
                                "admin_academic.confirm_attendance_correction",
                                "admin_academic.attendance_summary",
                            )
                        ),
                    },
                ],
            },
            {
                "group": "Examinations & Reports",
                "items": [
                    {
                        "label": "Grading Policies",
                        "label_kh": "គោលការណ៍វាយតម្លៃ",
                        "href": url_for("admin_academic.grading_home"),
                        "icon": "sliders",
                        "active": _is_active(
                            (
                                "admin_academic.grading_home",
                                "admin_academic.grading_policies",
                                "admin_academic.new_policy",
                                "admin_academic.edit_policy",
                                "admin_academic.policy_detail",
                                "admin_academic.new_assessment",
                                "admin_academic.edit_assessment",
                                "admin_academic.freeze_policy",
                                "admin_academic.results_preview",
                            )
                        ),
                    },
                    {
                        "label": "Gradebooks",
                        "label_kh": "សៀវភៅពិន្ទុ",
                        "href": url_for("admin_academic.gradebooks"),
                        "icon": "book",
                        "active": _is_active(
                            (
                                "admin_academic.gradebooks",
                                "admin_academic.gradebook",
                                "admin_academic.grade_correction",
                                "admin_academic.confirm_grade_correction",
                            )
                        ),
                    },
                    {
                        "label": "Result Publication",
                        "label_kh": "ប្រកាសលទ្ធផលសិក្សា",
                        "href": url_for("admin_academic.publications"),
                        "icon": "award",
                        "active": _is_active(
                            (
                                "admin_academic.publications",
                                "admin_academic.prepare_publication",
                                "admin_academic.confirm_publication",
                            )
                        ),
                    },
                    {
                        "label": "Published Reports",
                        "label_kh": "របាយការណ៍លទ្ធផល",
                        "href": url_for("admin_academic.reports"),
                        "icon": "file-text",
                        "active": _is_active("admin_academic.reports"),
                    },
                ],
            },
            {
                "group": "Academic Catalogs",
                "items": [
                    {
                        "label": "Academic Years",
                        "label_kh": "ឆ្នាំសិក្សា",
                        "href": url_for("admin_academic.directory", resource="years"),
                        "icon": "folder",
                        "active": _is_active((), resource="years"),
                    },
                    {
                        "label": "Terms & Calendars",
                        "label_kh": "ឆមាស និងប្រតិទិន",
                        "href": url_for("admin_academic.directory", resource="terms"),
                        "icon": "clock",
                        "active": _is_active((), resource="terms"),
                    },
                    {
                        "label": "Grade Levels",
                        "label_kh": "កម្រិតថ្នាក់",
                        "href": url_for("admin_academic.directory", resource="grades"),
                        "icon": "list",
                        "active": _is_active((), resource="grades"),
                    },
                    {
                        "label": "Curricula",
                        "label_kh": "កម្មវិធីសិក្សា",
                        "href": url_for("admin_academic.directory", resource="curricula"),
                        "icon": "book-open",
                        "active": _is_active((), resource="curricula")
                        or (request.endpoint == "admin_academic.add_offering" and bool(args)),
                    },
                    {
                        "label": "Subjects",
                        "label_kh": "មុខវិជ្ជា",
                        "href": url_for("admin_academic.directory", resource="subjects"),
                        "icon": "bookmark",
                        "active": _is_active((), resource="subjects"),
                    },
                    {
                        "label": "Classrooms",
                        "label_kh": "បន្ទប់រៀន",
                        "href": url_for("admin_academic.directory", resource="classrooms"),
                        "icon": "home",
                        "active": _is_active((), resource="classrooms"),
                    },
                ],
            },
        ]

    if role == "teacher":
        return [
            {
                "group": "Teaching Workspace",
                "items": [
                    {
                        "label": "Today & Overview",
                        "label_kh": "កាលវិភាគថ្ងៃនេះ",
                        "href": url_for("teacher.dashboard"),
                        "icon": "grid",
                        "active": _is_active("teacher.dashboard"),
                    },
                    {
                        "label": "Weekly Timetable",
                        "label_kh": "កាលវិភាគប្រចាំសប្ដាហ៍",
                        "href": url_for("teacher.schedule"),
                        "icon": "calendar",
                        "active": _is_active(("teacher.schedule", "teacher.attendance_sheet", "teacher.attendance_summary")),
                    },
                    {
                        "label": "Gradebooks & Scores",
                        "label_kh": "សៀវភៅពិន្ទុ",
                        "href": url_for("teacher.gradebooks"),
                        "icon": "book",
                        "active": _is_active(("teacher.gradebooks", "teacher.gradebook")),
                    },
                ],
            }
        ]

    if role in {"student", "parent"}:
        student_param = request.args.get("student_id")
        query_kwargs = {"student_id": student_param} if role == "parent" and student_param and student_param.isdigit() else {}
        group_title = "Student Portal" if role == "student" else "Guardian Portal"
        return [
            {
                "group": group_title,
                "items": [
                    {
                        "label": "Overview",
                        "label_kh": "ទិដ្ឋភាពរួម",
                        "href": url_for("portal.overview", **query_kwargs),
                        "icon": "grid",
                        "active": _is_active(
                            ("portal.student_dashboard", "portal.parent_dashboard", "portal.overview")
                        ),
                    },
                    {
                        "label": "Weekly Schedule",
                        "label_kh": "កាលវិភាគសិក្សា",
                        "href": url_for("portal.schedule_page", **query_kwargs),
                        "icon": "calendar",
                        "active": _is_active("portal.schedule_page"),
                    },
                    {
                        "label": "Attendance",
                        "label_kh": "វត្តមានសិក្សា",
                        "href": url_for("portal.attendance_page", **query_kwargs),
                        "icon": "check-square",
                        "active": _is_active("portal.attendance_page"),
                    },
                    {
                        "label": "Published Results",
                        "label_kh": "លទ្ធផលសិក្សា",
                        "href": url_for("portal.reports", **query_kwargs),
                        "icon": "award",
                        "active": _is_active("portal.reports"),
                    },
                ],
            }
        ]

    return []


def _super_admin_metrics() -> dict:
    """Read real account and security event counts within super_admin scope."""
    from app.extensions import db
    from app.models import AuditLog, User

    with Session(db.engine) as store:
        total_users = store.scalar(select(func.count(User.id)).where(User.deleted_at.is_(None))) or 0
        active_users = (
            store.scalar(
                select(func.count(User.id)).where(User.deleted_at.is_(None), User.is_active.is_(True))
            )
            or 0
        )
        inactive_users = total_users - active_users
        mfa_users = (
            store.scalar(
                select(func.count(User.id)).where(User.deleted_at.is_(None), User.mfa_enabled.is_(True))
            )
            or 0
        )
        pending_password_users = (
            store.scalar(
                select(func.count(User.id)).where(
                    User.deleted_at.is_(None),
                    User.is_active.is_(True),
                    User.must_change_password.is_(True),
                )
            )
            or 0
        )
        role_rows = store.execute(
            select(User.role, func.count(User.id))
            .where(User.deleted_at.is_(None))
            .group_by(User.role)
        ).all()
        role_counts = {role: count for role, count in role_rows}
        audit_total = store.scalar(select(func.count(AuditLog.id))) or 0
        security_alerts = (
            store.scalar(
                select(func.count(AuditLog.id)).where(
                    AuditLog.action.in_(("LOGIN_FAILED", "AUTHORIZATION_DENIED", "SESSION_HIJACK_DETECTED"))
                )
            )
            or 0
        )
    return {
        "total_users": total_users,
        "active_users": active_users,
        "inactive_users": inactive_users,
        "mfa_users": mfa_users,
        "pending_password_users": pending_password_users,
        "role_counts": role_counts,
        "audit_total": audit_total,
        "security_alerts": security_alerts,
    }


def _academic_admin_metrics() -> dict:
    """Read real academic setup and operational counts within academic_admin scope."""
    from app.extensions import db
    from app.models import (
        AcademicYear,
        AttendanceSession,
        Classroom,
        ClassSection,
        Curriculum,
        Enrollment,
        Gradebook,
        GradeLevel,
        GuardianLink,
        GuardianProfile,
        ResultPublication,
        StudentProfile,
        Subject,
        TeacherProfile,
        TeachingAssignment,
        Term,
        TermResult,
        TimetableSlot,
    )
    from app.services import academic_service

    today = academic_service.today()
    with Session(db.engine) as store:
        resource_counts = {
            "years": store.scalar(select(func.count(AcademicYear.id))) or 0,
            "terms": store.scalar(select(func.count(Term.id))) or 0,
            "grades": store.scalar(select(func.count(GradeLevel.id))) or 0,
            "curricula": store.scalar(select(func.count(Curriculum.id))) or 0,
            "subjects": store.scalar(select(func.count(Subject.id))) or 0,
            "classrooms": store.scalar(select(func.count(Classroom.id))) or 0,
            "classes": store.scalar(select(func.count(ClassSection.id))) or 0,
        }
        students_count = store.scalar(select(func.count(StudentProfile.id))) or 0
        teachers_count = store.scalar(select(func.count(TeacherProfile.id))) or 0
        guardians_count = store.scalar(select(func.count(GuardianProfile.id))) or 0
        active_enrollments = (
            store.scalar(
                select(func.count(Enrollment.id)).where(
                    Enrollment.status == "active",
                    Enrollment.start_date <= today,
                    Enrollment.end_exclusive > today,
                )
            )
            or 0
        )
        links_total = store.scalar(select(func.count(GuardianLink.id))) or 0
        links_pending = (
            store.scalar(select(func.count(GuardianLink.id)).where(GuardianLink.status == "pending")) or 0
        )
        assignments_count = (
            store.scalar(
                select(func.count(TeachingAssignment.id)).where(TeachingAssignment.status == "active")
            )
            or 0
        )
        slots_count = (
            store.scalar(select(func.count(TimetableSlot.id)).where(TimetableSlot.status == "active")) or 0
        )
        attendance_total = store.scalar(select(func.count(AttendanceSession.id))) or 0
        attendance_drafts = (
            store.scalar(
                select(func.count(AttendanceSession.id)).where(AttendanceSession.status == "draft")
            )
            or 0
        )
        gradebooks_total = store.scalar(select(func.count(Gradebook.id))) or 0
        gradebooks_submitted = (
            store.scalar(select(func.count(Gradebook.id)).where(Gradebook.status == "submitted")) or 0
        )
        published_reports = (
            store.scalar(
                select(func.count(TermResult.id))
                .join(ResultPublication, ResultPublication.id == TermResult.publication_id)
                .where(ResultPublication.status == "published")
            )
            or 0
        )
    return {
        "resource_counts": resource_counts,
        "students_count": students_count,
        "teachers_count": teachers_count,
        "guardians_count": guardians_count,
        "active_enrollments": active_enrollments,
        "links_total": links_total,
        "links_pending": links_pending,
        "assignments_count": assignments_count,
        "slots_count": slots_count,
        "attendance_total": attendance_total,
        "attendance_drafts": attendance_drafts,
        "gradebooks_total": gradebooks_total,
        "gradebooks_submitted": gradebooks_submitted,
        "published_reports": published_reports,
    }


def _teacher_metrics(user_id: int) -> dict:
    """Read strictly the signed-in teacher's own profile and assigned gradebook counts."""
    from app.extensions import db
    from app.models import Gradebook, TeacherProfile, TeachingAssignment

    with Session(db.engine) as store:
        profile = store.scalar(select(TeacherProfile).where(TeacherProfile.user_id == user_id))
        if profile is None:
            return {"profile": None, "gradebooks": {"total": 0, "draft": 0, "returned": 0, "submitted": 0, "approved": 0}}
        rows = store.execute(
            select(Gradebook.status, func.count(Gradebook.id))
            .join(TeachingAssignment, TeachingAssignment.id == Gradebook.teaching_assignment_id)
            .where(TeachingAssignment.teacher_id == profile.id)
            .group_by(Gradebook.status)
        ).all()
        counts = {"draft": 0, "returned": 0, "submitted": 0, "approved": 0}
        for state, count in rows:
            if state in counts:
                counts[state] = count
        counts["total"] = sum(counts.values())
        return {
            "profile": {
                "code": profile.teacher_code,
                "name_kh": profile.full_name_kh,
                "name_en": profile.full_name_en,
            },
            "gradebooks": counts,
        }


def register_ui_context(app) -> None:
    @app.context_processor
    def inject_ui_context() -> dict:
        if not has_request_context():
            return {}
        identity = getattr(g, "sms_identity", None)
        if identity is None or identity.phase != "full" or not current_user.is_authenticated:
            return {"ui_nav_groups": [], "ui_role_en": None, "ui_role_kh": None, "ui_metrics": None}

        role = current_user.role
        role_en, role_kh = ROLE_LABELS.get(role, (role.replace("_", " ").title(), ""))
        nav_groups = build_role_navigation(role)
        metrics = None
        endpoint = request.endpoint or ""
        try:
            if endpoint == "admin_super.dashboard" and role == "super_admin":
                metrics = _super_admin_metrics()
            elif endpoint == "admin_academic.dashboard" and role == "academic_admin":
                metrics = _academic_admin_metrics()
            elif endpoint in {"teacher.dashboard", "teacher.schedule"} and role == "teacher":
                metrics = _teacher_metrics(current_user.id)
        except SQLAlchemyError:
            metrics = None

        return {
            "ui_nav_groups": nav_groups,
            "ui_role_en": role_en,
            "ui_role_kh": role_kh,
            "ui_metrics": metrics,
        }
