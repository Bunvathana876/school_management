"""Synthetic demonstration data for all five roles, written inside the database guards.

Setup and historical source records (classes, enrollments, timetable, attendance,
scores) are created with the ORM in one transaction, so every PostgreSQL trigger
still validates them. This mirrors the backend's own publication test fixture.

Published results are never written directly. Semester 1 is staged and confirmed
through the real routes — login, MFA, preview, step-up and confirmation — exactly
as an academic administrator would do it.
"""

from __future__ import annotations

import json
import re
import secrets
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Iterator
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Phnom_Penh")
HTML = {"Accept": "text/html"}
RULES = {"late_weight": "1", "include_excused": False, "edit_window_hours": 48}
THRESHOLDS = {"A": 90, "B": 80, "C": 70, "D": 60, "E": 50, "F": 0}
SCHOOL = {
    "school_name_kh": "សាលាបឋម និងមធ្យមសិក្សាគំរូ",
    "school_name_en": "Demonstration Private School",
}


def weekly(first: date, end_exclusive: date, weekday: int) -> Iterator[date]:
    day = first + timedelta(days=(weekday - first.weekday()) % 7)
    while day < end_exclusive:
        yield day
        day += timedelta(days=7)


def mark_for(student_index: int, lesson_index: int) -> tuple[str, str | None]:
    """Deterministic, mostly-present synthetic pattern."""
    if (lesson_index + 3 * student_index) % 17 == 0:
        return "absent", None
    if (lesson_index + student_index) % 11 == 0:
        return "late", "Arrived after the bell"
    if (lesson_index + 5 * student_index) % 23 == 0:
        return "excused", None
    return "present", None


def seed_records(flask_app, creds: dict) -> int:
    """Create or reuse all source records. Returns the semester-1 term id."""
    import pyotp
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import (
        AcademicYear,
        Assessment,
        AttendanceRecord,
        AttendanceSession,
        Classroom,
        ClassSection,
        Curriculum,
        CurriculumSubject,
        Enrollment,
        Gradebook,
        GradeLevel,
        GradingPolicy,
        GuardianLink,
        GuardianProfile,
        PolicySubject,
        SchoolSetting,
        StudentProfile,
        StudentScore,
        Subject,
        TeacherProfile,
        TeachingAssignment,
        Term,
        TimetableSlot,
        User,
    )

    with flask_app.app_context(), Session(db.engine) as store, store.begin():
        active_key, keys = flask_app.extensions["sms_mfa_keys"]
        now = store.execute(select(db.func.now())).scalar_one()
        today = now.astimezone(ZONE).date()

        def one(model, **lookup):
            return store.scalar(select(model).filter_by(**lookup))

        def get_or_create(model, lookup: dict, **values):
            row = one(model, **lookup)
            if row is None:
                row = model(**lookup, **values)
                store.add(row)
                store.flush()
            return row

        def ensure_account(code: str, role: str, *, mfa: bool) -> User:
            entry = creds["accounts"].get(code, {})
            password = entry.get("password") or secrets.token_urlsafe(16) + "Aa1"
            totp = entry.get("totp_secret") or (pyotp.random_base32() if mfa else None)
            user = one(User, user_code=code)
            if user is None:
                user = User(
                    user_code=code,
                    login_normalized=code.casefold(),
                    role=role,
                    is_active=True,
                    must_change_password=False,
                )
                user.set_password(password)
                store.add(user)
                store.flush()
            else:
                user.is_active = True
                user.must_change_password = False
                if not user.check_password(password):
                    user.set_password(password)
            if mfa and not user.mfa_enabled:
                # Same envelope as identity_service._encrypt: [context, secret].
                envelope = json.dumps([f"user:{user.id}", totp]).encode()
                user.encrypted_mfa_secret = keys[active_key].encrypt(envelope)
                user.mfa_key_version = active_key
                user.mfa_last_accepted_step = 0
                user.mfa_enabled = True
            creds["accounts"][code] = {
                "role": role,
                "user_code": code,
                "password": password,
                "totp_secret": totp if mfa else None,
            }
            # Password, role and MFA writes make BEFORE triggers bump
            # auth_version; reload so later stamps match the stored value.
            store.flush()
            store.refresh(user)
            return user

        ensure_account("ADM-001", "super_admin", mfa=True)
        admin = ensure_account("ACA-001", "academic_admin", mfa=True)
        teacher_user = ensure_account("TCH-001", "teacher", mfa=False)
        student_user = ensure_account("STU-001", "student", mfa=False)
        parent_user = ensure_account("PAR-001", "parent", mfa=False)

        for key, value in SCHOOL.items():
            if store.get(SchoolSetting, key) is None:
                store.add(SchoolSetting(key=key, value=value, updated_by=admin.id))
        store.flush()

        teacher = get_or_create(
            TeacherProfile,
            {"teacher_code": "TCH-P01"},
            full_name_kh="សុខ ចាន់ថា",
            full_name_en="Sok Chantha",
            user_id=teacher_user.id,
        )
        students = [
            get_or_create(
                StudentProfile,
                {"student_code": "STU-P01"},
                full_name_kh="ចាន់ សុភា",
                full_name_en="Chan Sophea",
                user_id=student_user.id,
            ),
            get_or_create(
                StudentProfile,
                {"student_code": "STU-P02"},
                full_name_kh="លី មករា",
                full_name_en="Ly Makara",
            ),
        ]
        guardian = get_or_create(
            GuardianProfile,
            {"guardian_code": "GRD-P01"},
            full_name_kh="ចាន់ វណ្ណា",
            full_name_en="Chan Vanna",
            user_id=parent_user.id,
        )
        for student in students:
            get_or_create(
                GuardianLink,
                {"guardian_id": guardian.id, "student_id": student.id},
                relationship_kh="មាតាបិតា",
                relationship_en="Parent",
                status="active",
                verified_by=admin.id,
                verified_at=now,
                verification_reference=f"VER-2026-{student.id:03d}",
            )

        year = one(AcademicYear, code="DEMO-2026")
        year.status, year.is_current = "open", True
        grade7 = one(GradeLevel, code="G7")
        curriculum = one(Curriculum, grade_level_id=grade7.id, stream="general")
        math = get_or_create(
            Subject, {"code": "MATH-07"}, name_kh="គណិតវិទ្យា", name_en="Mathematics"
        )
        khmer = get_or_create(
            Subject,
            {"code": "KHM-07"},
            name_kh="អក្សរសាស្ត្រខ្មែរ",
            name_en="Khmer Literature",
        )
        offerings = {
            subject.code: get_or_create(
                CurriculumSubject,
                {"curriculum_id": curriculum.id, "subject_id": subject.id},
                is_required=True,
            )
            for subject in (math, khmer)
        }
        room = get_or_create(
            Classroom,
            {"room_code": "R-201"},
            label="Room 201",
            building="Building A",
            capacity=35,
        )

        def build_term(
            term: Term,
            policy: GradingPolicy,
            section_code: str,
            names: tuple[str, str],
            exams: dict[str, list[tuple]],
            lessons: dict[str, list[tuple[int, time, time]]],
            scored_subjects: dict[str, str],
        ) -> None:
            """Section, frozen policy, roster, timetable, attendance and gradebooks.

            scored_subjects maps a subject code to the final gradebook state:
            "approved", "submitted" or "draft" (draft keeps future work for the
            teacher). Attendance is recorded for every lesson before today.
            """
            section = get_or_create(
                ClassSection,
                {"code": section_code},
                term_id=term.id,
                curriculum_id=curriculum.id,
                name_kh=names[0],
                name_en=names[1],
                homeroom_teacher_id=teacher.id,
                default_room_id=room.id,
                max_students=30,
                status="active",
            )
            placements = [
                get_or_create(
                    Enrollment,
                    {"student_id": s.id, "class_section_id": section.id},
                    start_date=term.start_date,
                    end_exclusive=term.end_exclusive,
                    reason="Initial enrollment",
                    created_by=admin.id,
                )
                for s in students
            ]
            if policy.status == "draft":
                for code, rows in exams.items():
                    offering = PolicySubject(
                        grading_policy_id=policy.id,
                        curriculum_subject_id=offerings[code].id,
                        coefficient=Decimal("2"),
                    )
                    store.add(offering)
                    store.flush()
                    for exam_code, kind, name, day, weight in rows:
                        store.add(
                            Assessment(
                                policy_subject_id=offering.id,
                                code=exam_code,
                                kind=kind,
                                name=name,
                                local_date=day,
                                max_score=Decimal("100"),
                                weight=Decimal(weight),
                            )
                        )
                store.flush()
                policy.status, policy.frozen_at, policy.approved_by = (
                    "frozen",
                    now,
                    admin.id,
                )
                store.flush()
                term.grading_policy_id = policy.id
                store.flush()

            for code, slots in lessons.items():
                assignment = one(
                    TeachingAssignment,
                    class_section_id=section.id,
                    curriculum_subject_id=offerings[code].id,
                )
                if assignment is not None:
                    continue  # Built on an earlier run; history is immutable.
                assignment = TeachingAssignment(
                    teacher_id=teacher.id,
                    class_section_id=section.id,
                    curriculum_subject_id=offerings[code].id,
                    start_date=term.start_date,
                    end_exclusive=term.end_exclusive,
                )
                store.add(assignment)
                store.flush()
                for weekday, starts, ends in slots:
                    slot = TimetableSlot(
                        teaching_assignment_id=assignment.id,
                        classroom_id=room.id,
                        weekday=weekday,
                        start_time=starts,
                        end_time=ends,
                        start_date=term.start_date,
                        end_exclusive=term.end_exclusive,
                    )
                    store.add(slot)
                    store.flush()
                    last = min(term.end_exclusive, today)
                    for n, day in enumerate(weekly(term.start_date, last, weekday)):
                        occurrence = AttendanceSession(
                            timetable_slot_id=slot.id,
                            grading_policy_id=policy.id,
                            local_date=day,
                            scheduled_end_at=datetime.combine(
                                day, ends, tzinfo=ZONE
                            ).astimezone(timezone.utc),
                        )
                        store.add(occurrence)
                        store.flush()
                        for i, placement in enumerate(placements):
                            status, remark = mark_for(i, n)
                            store.add(
                                AttendanceRecord(
                                    attendance_session_id=occurrence.id,
                                    enrollment_id=placement.id,
                                    status=status,
                                    remark=remark,
                                )
                            )
                        store.flush()
                        occurrence.status = "submitted"
                        occurrence.submitted_by = teacher_user.id
                        occurrence.submitted_at = now
                        store.flush()

                book = Gradebook(
                    teaching_assignment_id=assignment.id,
                    grading_policy_id=policy.id,
                )
                store.add(book)
                store.flush()
                target = scored_subjects[code]
                due = store.scalars(
                    select(Assessment)
                    .join(PolicySubject)
                    .where(
                        PolicySubject.grading_policy_id == policy.id,
                        PolicySubject.curriculum_subject_id == offerings[code].id,
                        Assessment.local_date < today,
                    )
                    .order_by(Assessment.local_date)
                ).all()
                if target == "draft":
                    due = due[:1]  # Leave later assessments for the teacher.
                for exam_index, exam in enumerate(due):
                    for i, placement in enumerate(placements):
                        score = Decimal(92 - 9 * i - 3 * exam_index + 2 * (code == "KHM-07"))
                        store.add(
                            StudentScore(
                                gradebook_id=book.id,
                                assessment_id=exam.id,
                                student_id=placement.student_id,
                                enrollment_id=placement.id,
                                status="recorded",
                                score=score,
                                recorded_by=teacher_user.id,
                            )
                        )
                store.flush()
                if target in {"submitted", "approved"}:
                    book.status = "submitted"
                    book.submitted_by = teacher_user.id
                    book.submitted_at = now
                    store.flush()
                if target == "approved":
                    book.status = "approved"
                    book.reviewed_by = admin.id
                    book.reviewed_at = now
                    store.flush()

        def ensure_policy(term: Term, version: int) -> GradingPolicy:
            return get_or_create(
                GradingPolicy,
                {"term_id": term.id, "policy_version": version},
                status="draft",
                is_demo=True,
                thresholds=THRESHOLDS,
                pass_threshold=Decimal("50"),
                attendance_warning_threshold=Decimal("80"),
                attendance_rules=RULES,
                missing_score_rule="block_publication",
                rounding_rule="ROUND_HALF_UP_2DP",
                tie_rule="competition",
                cohort_rule="term_end",
            )

        # Semester 1 has ended: complete history, approved books, ready to publish.
        # Policy v1 is the seed_initial draft (late weight 0.5, rejected by the
        # attendance rules), so v2 is the reviewed version selected for the term.
        term1 = one(Term, code="DEMO-S1")
        if term1.current_publication_id is None:
            term1.status = "open"
            store.flush()
            build_term(
                term1,
                ensure_policy(term1, 2),
                "G7-S1A",
                ("ថ្នាក់ទី៧ ក (ឆមាសទី១)", "Grade 7A (Semester 1)"),
                exams={
                    "MATH-07": [
                        ("S1-M1", "monthly_exam", "Monthly Exam (March)", date(2026, 3, 16), "40"),
                        ("S1-M2", "semester_exam", "Semester 1 Mathematics Exam", date(2026, 6, 15), "60"),
                    ],
                    "KHM-07": [
                        ("S1-K1", "semester_exam", "Semester 1 Khmer Literature Exam", date(2026, 6, 17), "100"),
                    ],
                },
                lessons={
                    "MATH-07": [(0, time(8, 0), time(9, 0))],
                    "KHM-07": [(2, time(8, 0), time(9, 0))],
                },
                scored_subjects={"MATH-07": "approved", "KHM-07": "approved"},
            )

        # Semester 2 is current: teacher work in progress and one book awaiting review.
        term2 = get_or_create(
            Term,
            {"academic_year_id": year.id, "code": "DEMO-S2"},
            name="DEMO semester 2",
            program_type="k12_khmer",
            start_date=date(2026, 7, 1),
            end_exclusive=date(2027, 1, 1),
            status="open",
        )
        build_term(
            term2,
            ensure_policy(term2, 1),
            "G7-A",
            ("ថ្នាក់ទី៧ ក", "Grade 7 Section A"),
            exams={
                "MATH-07": [
                    ("S2-M1", "monthly_exam", "Monthly Exam (October)", date(2026, 10, 15), "40"),
                    ("S2-M2", "semester_exam", "Semester 2 Mathematics Exam", date(2026, 12, 1), "60"),
                ],
                "KHM-07": [
                    ("S2-K1", "semester_exam", "Semester 2 Khmer Literature Exam", date(2026, 12, 2), "100"),
                ],
            },
            lessons={
                # Overlapping 48-hour edit windows keep at least one editable lesson
                # available at every hour of the week (Mon/Wed/Fri/Sat).
                "MATH-07": [(0, time(8, 0), time(9, 0)), (2, time(8, 0), time(9, 0))],
                "KHM-07": [(4, time(8, 0), time(9, 0)), (5, time(10, 0), time(11, 0))],
            },
            scored_subjects={"MATH-07": "draft", "KHM-07": "submitted"},
        )
        return term1.id


def publish_term(create_app, creds: dict, term_id: int) -> bool:
    """Stage and confirm one publication through the real routes. Idempotent."""
    import pyotp
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import ClassSection, Enrollment, Term

    flask_app = create_app()
    with flask_app.app_context(), Session(db.engine) as store:
        term = store.get(Term, term_id)
        if term.current_publication_id is not None:
            return False
        cohort_date = term.end_exclusive - timedelta(days=1)
        student_ids = store.scalars(
            select(Enrollment.student_id)
            .join(ClassSection)
            .where(
                ClassSection.term_id == term_id,
                Enrollment.start_date <= cohort_date,
                Enrollment.end_exclusive > cohort_date,
            )
        ).all()

    account = creds["accounts"]["ACA-001"]
    totp = pyotp.TOTP(account["totp_secret"])
    client = flask_app.test_client()

    def token(path: str) -> str:
        page = client.get(path, headers=HTML)
        if page.status_code != 200:
            raise SystemExit(f"GET {path} returned {page.status_code}")
        return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text).group(1)

    def post(path: str, data: dict, *, form_path: str | None = None, expect: int = 303):
        response = client.post(
            path, data={**data, "csrf_token": token(form_path or path)}, headers=HTML
        )
        if response.status_code != expect:
            raise SystemExit(
                f"POST {path} returned {response.status_code}, expected {expect}"
            )
        return response

    post("/login", {"identifier": "ACA-001", "password": account["password"]})
    post("/mfa/verify", {"code": totp.now()})
    path = f"/admin/academic/terms/{term_id}/publication"
    preview = client.get(path, headers=HTML)
    if preview.status_code != 200:
        raise SystemExit(f"Publication preview refused ({preview.status_code})")
    digest = re.search(r'name="source_digest"[^>]*value="([^"]+)"', preview.text).group(1)
    values = {
        "source_digest": digest,
        "reason": "Synthetic semester 1 demonstration reviewed for the frontend.",
    }
    for i, key in enumerate(student_ids):
        values[f"remarks-{i}-student_id"] = key
        values[f"remarks-{i}-remark"] = "ខិតខំរៀនសូត្របានល្អ / Consistent effort."
    confirm = post(path, values).location
    challenge = client.get(confirm, headers=HTML)
    if challenge.status_code != 302 or not challenge.location.endswith("/step-up"):
        raise SystemExit("Publication confirmation did not request step-up proof")
    # The login code used this 30-second step; step-up needs a later one.
    later = datetime.now(timezone.utc) + timedelta(seconds=30)
    post("/step-up", {"password": account["password"], "code": totp.at(later)})
    post(confirm, {"confirmed": "y"})
    post("/logout", {}, form_path="/admin/academic/reports")
    return True
