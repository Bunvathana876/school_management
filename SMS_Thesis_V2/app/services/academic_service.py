"""Academic setup and verified guardian authority; each write owns its audit transaction."""

import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, Conflict, NotFound

from app.extensions import db
from app.models import (
    AcademicYear,
    Classroom,
    ClassSection,
    Curriculum,
    CurriculumSubject,
    Enrollment,
    GradeLevel,
    GuardianLink,
    GuardianProfile,
    PolicySubject,
    StudentProfile,
    Subject,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
    User,
)
from app.security import sessions
from app.services.audit_service import AUDIT_FIELDS, log_audit

RESOURCES = {
    "years": (
        AcademicYear,
        "Academic years",
        ("code", "name", "start_date", "end_exclusive", "is_current", "status"),
        ("code", "start_date", "end_exclusive"),
    ),
    "terms": (
        Term,
        "Terms & calendars",
        (
            "academic_year_id",
            "code",
            "name",
            "program_type",
            "start_date",
            "end_exclusive",
            "status",
        ),
        ("academic_year_id", "code", "program_type", "start_date", "end_exclusive"),
    ),
    "grades": (
        GradeLevel,
        "Grade levels",
        ("code", "name_kh", "name_en", "education_level", "ordinal", "is_active"),
        ("code", "ordinal", "education_level"),
    ),
    "curricula": (
        Curriculum,
        "Curriculum versions",
        (
            "grade_level_id",
            "stream",
            "curriculum_version",
            "effective_date",
            "is_active",
        ),
        ("grade_level_id", "stream", "curriculum_version", "effective_date"),
    ),
    "subjects": (
        Subject,
        "Subjects",
        ("code", "name_kh", "name_en", "is_active"),
        ("code",),
    ),
    "classrooms": (
        Classroom,
        "Classrooms",
        ("room_code", "label", "building", "capacity", "is_active"),
        ("room_code",),
    ),
    "classes": (
        ClassSection,
        "Class sections",
        (
            "code",
            "name_kh",
            "name_en",
            "term_id",
            "curriculum_id",
            "homeroom_teacher_id",
            "default_room_id",
            "max_students",
            "status",
        ),
        ("code", "term_id", "curriculum_id"),
    ),
}
PROFILES = {
    "students": (StudentProfile, "student_code", "student"),
    "teachers": (TeacherProfile, "teacher_code", "teacher"),
    "guardians": (GuardianProfile, "guardian_code", "parent"),
}
REASONS = {
    "initial_setup": "Approved academic setup",
    "approved_correction": "Approved editable setup correction",
    "archive": "Approved academic archival",
    "restore": "Approved reference restoration",
}
LINK_ACTION = "academic.guardian.authority"


def transaction(**kwargs):
    return sessions.authorized_transaction(
        "academic_admin", object_check=lambda actor, store: True, **kwargs
    )


def today():
    return sessions.now_utc().astimezone(ZoneInfo("Asia/Phnom_Penh")).date()


def resource(name):
    if name not in RESOURCES:
        raise NotFound()
    return RESOURCES[name]


def resource_scope(actor, resource, row_id=None):
    if actor.role != "academic_admin" or resource not in RESOURCES:
        return False
    if row_id is None:
        return True
    return row_scope(actor, RESOURCES[resource][0], row_id)


def row_scope(actor, model, row_id):
    if (
        actor.role != "academic_admin"
        or type(row_id) is not int
        or not 0 < row_id < 2**63
    ):
        return False
    with Session(db.engine) as store:
        return store.scalar(select(model.id).where(model.id == row_id)) is not None


def profile_scope(actor, kind):
    return actor.role == "academic_admin" and kind in PROFILES


def curriculum_scope(actor, row_id):
    return row_scope(actor, Curriculum, row_id)


def class_scope(actor, section_id):
    return row_scope(actor, ClassSection, section_id)


def enrollment_scope(actor, enrollment_id):
    return row_scope(actor, Enrollment, enrollment_id)


def get_row(store, model, row_id):
    row = store.get(model, row_id)
    if row is None:
        raise NotFound()
    return row


def version_check(row, expected):
    if type(expected) is not int or row.version != expected:
        raise Conflict("This record changed. Reload it and review the current details.")


def active(row):
    return row.is_active and row.deleted_at is None


def editable_term(store, term_id):
    term = get_row(store, Term, term_id)
    year = get_row(store, AcademicYear, term.academic_year_id)
    if term.status not in {"setup", "open"} or year.status not in {"setup", "open"}:
        raise Conflict("The term or academic year is closed, locked or archived.")
    return term


def interval(first, last):
    try:
        if type(first) is not date or type(last) is not date or first > last:
            raise ValueError()
        return first, last + timedelta(days=1)
    except (TypeError, ValueError, OverflowError):
        raise BadRequest("Enter a valid, nonempty date interval.") from None


def audit(store, actor, row, action, before=None, reason="Approved academic setup"):
    fields = AUDIT_FIELDS[row.__tablename__]
    after = {k: getattr(row, k) for k in fields}
    log_audit(
        actor.id,
        action,
        row.__tablename__,
        row.id,
        old_data=before,
        new_data=after,
        session=store,
        reason=reason,
    )


def snapshot(row):
    return {key: getattr(row, key) for key in AUDIT_FIELDS[row.__tablename__]}


def list_resource(name, *, page=1, q=""):
    model, _title, _fields, _ = resource(name)
    if not 1 <= page <= 100000 or len(q) > 100:
        raise BadRequest()
    query = select(model)
    search = [
        getattr(model, k)
        for k in ("code", "room_code", "name", "name_kh", "name_en", "label")
        if hasattr(model, k)
    ]
    if q and search:
        pattern = (
            "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        )
        query = query.where(or_(*(c.ilike(pattern, escape="\\") for c in search)))
    with transaction() as (store, actor):
        total = store.scalar(select(func.count()).select_from(query.subquery()))
        rows = store.scalars(
            query.order_by(model.id).offset((page - 1) * 25).limit(25)
        ).all()
        log_audit(
            actor.id,
            "READ",
            model.__tablename__,
            None,
            session=store,
            reason="Academic setup directory viewed",
        )
        return rows, total


def read_resource(name, row_id):
    with transaction() as (store, actor):
        row = get_row(store, resource(name)[0], row_id)
        log_audit(
            actor.id,
            "READ",
            row.__tablename__,
            row.id,
            session=store,
            reason="Academic setup detail viewed",
        )
        return row


def _exists(store, query):
    return store.scalar(query.limit(1)) is not None


def _dependent_sections(store, name, row):
    query = (
        select(ClassSection.id)
        .join(Term, Term.id == ClassSection.term_id)
        .where(Term.status != "archived")
    )
    if name == "grades":
        query = query.join(
            Curriculum, Curriculum.id == ClassSection.curriculum_id
        ).where(Curriculum.grade_level_id == row.id)
    elif name == "curricula":
        query = query.where(ClassSection.curriculum_id == row.id)
    elif name == "subjects":
        query = query.join(
            CurriculumSubject,
            CurriculumSubject.curriculum_id == ClassSection.curriculum_id,
        ).where(CurriculumSubject.subject_id == row.id)
    elif name == "classrooms":
        return _exists(
            store, query.where(ClassSection.default_room_id == row.id)
        ) or _exists(
            store, select(TimetableSlot.id).where(TimetableSlot.classroom_id == row.id)
        )
    return _exists(store, query)


def save_resource(
    name, data, *, row_id=None, expected_version=None, reason="initial_setup"
):
    model, _, fields, immutable = resource(name)
    if reason not in REASONS or set(data) != set(fields):
        raise BadRequest("Invalid setup operation.")
    with transaction() as (store, actor):
        row = get_row(store, model, row_id) if row_id else model()
        before = snapshot(row) if row_id else None
        if row_id:
            version_check(row, expected_version)
            if any(data[k] != getattr(row, k) for k in immutable):
                raise Conflict(
                    "Identity, dates and curriculum scope are preserved. Create a new record/version instead."
                )
            if getattr(row, "status", None) in {
                "locked",
                "published",
                "archived",
                "closed",
            }:
                raise Conflict("This historical record is read-only.")
        if name == "years":
            if data["is_current"] and data["status"] not in {"setup", "open"}:
                raise Conflict("Only a setup or open academic year can be current.")
            if (
                data["status"] in {"closed", "archived"}
                and row_id
                and _exists(
                    store,
                    select(Term.id).where(
                        Term.academic_year_id == row.id, Term.status != "archived"
                    ),
                )
            ):
                raise Conflict(
                    "Archive the year’s terms through their reviewed workflows first."
                )
            if data["is_current"]:
                for prior in store.scalars(
                    select(AcademicYear).where(
                        AcademicYear.is_current.is_(True),
                        AcademicYear.id != (row_id or 0),
                    )
                ):
                    prior_before = snapshot(prior)
                    prior.is_current = False
                    store.flush()
                    audit(store, actor, prior, "UPDATE", prior_before, REASONS[reason])
        elif name == "terms":
            year = get_row(store, AcademicYear, data["academic_year_id"])
            if (
                year.status not in {"setup", "open"}
                or not year.start_date
                <= data["start_date"]
                < data["end_exclusive"]
                <= year.end_exclusive
            ):
                raise Conflict("Term dates must fit inside an editable academic year.")
            if (
                data["status"] == "archived"
                and row_id
                and _exists(
                    store,
                    select(ClassSection.id).where(
                        ClassSection.term_id == row.id, ClassSection.status == "active"
                    ),
                )
            ):
                raise Conflict("Archive active classes before archiving their term.")
        elif name == "curricula":
            if (
                not active(get_row(store, GradeLevel, data["grade_level_id"]))
                and data["is_active"]
            ):
                raise Conflict("Choose an active grade level.")
        elif name == "classes":
            term = editable_term(store, data["term_id"])
            curriculum = get_row(store, Curriculum, data["curriculum_id"])
            grade = get_row(store, GradeLevel, curriculum.grade_level_id)
            room = get_row(store, Classroom, data["default_room_id"])
            if (
                term.program_type != "k12_khmer"
                or not active(curriculum)
                or not active(grade)
                or curriculum.effective_date > term.start_date
            ):
                raise Conflict("Choose an effective K–12 curriculum and term.")
            if not active(room) or data["max_students"] > room.capacity:
                raise Conflict("The class exceeds the active classroom capacity.")
            if data["homeroom_teacher_id"]:
                teacher = get_row(store, TeacherProfile, data["homeroom_teacher_id"])
                account = store.get(User, teacher.user_id) if teacher.user_id else None
                if (
                    not active(teacher)
                    or account
                    and (not active(account) or account.role != "teacher")
                ):
                    raise Conflict(
                        "Choose an active teacher profile with an eligible linked account."
                    )
            if row_id and data["max_students"] < row.max_students:
                raise Conflict("Historical class capacity cannot shrink.")
            if (
                row_id
                and data["status"] == "archived"
                and (
                    _exists(
                        store,
                        select(Enrollment.id).where(
                            Enrollment.class_section_id == row.id,
                            Enrollment.status == "active",
                        ),
                    )
                    or _exists(
                        store,
                        select(TeachingAssignment.id).where(
                            TeachingAssignment.class_section_id == row.id,
                            TeachingAssignment.status == "active",
                        ),
                    )
                )
            ):
                raise Conflict("The class still has active placements or assignments.")
        if row_id and name in {"grades", "curricula", "subjects", "classrooms"}:
            if not data["is_active"] and _dependent_sections(store, name, row):
                raise Conflict(
                    "This reference is still used by a non-archived class or timetable."
                )
            # Referenced labels cannot silently rewrite locked-term history.
            if any(data[k] != getattr(row, k) for k in fields if k != "is_active"):
                locked = (
                    select(ClassSection.id)
                    .join(Term)
                    .where(Term.status.in_(["published", "locked", "archived"]))
                )
                if name == "grades":
                    locked = locked.join(Curriculum).where(
                        Curriculum.grade_level_id == row.id
                    )
                elif name == "curricula":
                    locked = locked.where(ClassSection.curriculum_id == row.id)
                elif name == "subjects":
                    locked = locked.join(
                        CurriculumSubject,
                        CurriculumSubject.curriculum_id == ClassSection.curriculum_id,
                    ).where(CurriculumSubject.subject_id == row.id)
                else:
                    locked = locked.where(ClassSection.default_room_id == row.id)
                if _exists(store, locked):
                    raise Conflict(
                        "A locked or historical term references this record."
                    )
        for key, value in data.items():
            setattr(row, key, value)
        if "is_active" in fields:
            row.deleted_at = None if row.is_active else sessions.now_utc()
        if not row_id:
            store.add(row)
        store.flush()
        audit(
            store,
            actor,
            row,
            "CREATE" if not row_id else "UPDATE",
            before,
            REASONS[reason],
        )
        return row.id


def choice_data():
    """Bounded metadata only; never password, MFA or contact fields."""
    with transaction() as (store, _actor):

        def rows(model, label, conditions=()):
            return [
                (r.id, label(r))
                for r in store.scalars(
                    select(model).where(*conditions).order_by(model.id).limit(1000)
                )
            ]

        data = {
            "academic_year_id": rows(AcademicYear, lambda r: f"{r.code} · {r.name}"),
            "term_id": rows(
                Term,
                lambda r: f"{r.code} · {r.name}",
                (Term.program_type == "k12_khmer",),
            ),
            "grade_level_id": rows(GradeLevel, lambda r: f"{r.code} · {r.name_en}"),
            "curriculum_id": rows(
                Curriculum,
                lambda r: (
                    f"#{r.id} · grade #{r.grade_level_id} · {r.stream} v{r.curriculum_version}"
                ),
            ),
            "default_room_id": rows(
                Classroom, lambda r: f"{r.room_code} · {r.label} ({r.capacity} seats)"
            ),
            "homeroom_teacher_id": [(0, "No homeroom teacher")]
            + rows(TeacherProfile, lambda r: f"{r.teacher_code} · {r.full_name_kh}"),
            "student_id": rows(
                StudentProfile,
                lambda r: f"{r.student_code} · {r.full_name_kh}",
                (
                    StudentProfile.is_active.is_(True),
                    StudentProfile.status == "active",
                    StudentProfile.deleted_at.is_(None),
                ),
            ),
            "guardian_id": rows(
                GuardianProfile,
                lambda r: f"{r.guardian_code} · {r.full_name_kh}",
                (
                    GuardianProfile.is_active.is_(True),
                    GuardianProfile.deleted_at.is_(None),
                ),
            ),
            "subject_id": rows(
                Subject,
                lambda r: f"{r.code} · {r.name_en}",
                (Subject.is_active.is_(True), Subject.deleted_at.is_(None)),
            ),
        }
        return data


def register_profile(kind, data):
    if kind not in PROFILES or set(data) != {
        "profile_code",
        "full_name_kh",
        "full_name_en",
        "user_id",
    }:
        raise BadRequest()
    model, code, role = PROFILES[kind]
    with transaction() as (store, actor):
        if data["user_id"]:
            user = get_row(store, User, data["user_id"])
            if user.role != role or not active(user):
                raise Conflict(
                    "The login account is inactive or has an incompatible role."
                )
        row = model(
            **{
                code: data["profile_code"],
                "full_name_kh": data["full_name_kh"],
                "full_name_en": data["full_name_en"] or None,
                "user_id": data["user_id"] or None,
            }
        )
        store.add(row)
        store.flush()
        audit(store, actor, row, "CREATE", reason="Minimal school profile registered")
        return row.id


def profile_accounts(kind):
    if kind not in PROFILES:
        raise NotFound()
    model, _, role = PROFILES[kind]
    with transaction() as (store, _):
        return [(0, "No login account")] + list(
            store.execute(
                select(User.id, User.user_code)
                .where(
                    User.role == role,
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                    ~select(model.id).where(model.user_id == User.id).exists(),
                )
                .order_by(User.id)
                .limit(1000)
            )
        )


def add_offering(curriculum_id, subject_id, is_required, expected_version):
    with transaction() as (store, actor):
        row = get_row(store, Curriculum, curriculum_id)
        version_check(row, expected_version)
        subject = get_row(store, Subject, subject_id)
        if not active(row) or not active(subject):
            raise Conflict("Curriculum and subject must be active.")
        if _exists(
            store, select(ClassSection.id).where(ClassSection.curriculum_id == row.id)
        ) or _exists(
            store,
            select(PolicySubject.id)
            .join(CurriculumSubject)
            .where(CurriculumSubject.curriculum_id == row.id),
        ):
            raise Conflict(
                "This curriculum is already referenced. Create a new curriculum version."
            )
        offering = CurriculumSubject(
            curriculum_id=row.id, subject_id=subject.id, is_required=is_required
        )
        store.add(offering)
        store.flush()
        audit(store, actor, offering, "CREATE", reason="Curriculum subject offered")


def list_links(page=1):
    if not 1 <= page <= 100000:
        raise BadRequest()
    with transaction() as (store, actor):
        query = (
            select(
                GuardianLink, GuardianProfile.guardian_code, StudentProfile.student_code
            )
            .join(GuardianProfile, GuardianProfile.id == GuardianLink.guardian_id)
            .join(StudentProfile, StudentProfile.id == GuardianLink.student_id)
        )
        total = store.scalar(select(func.count()).select_from(query.subquery()))
        rows = store.execute(
            query.order_by(GuardianLink.id.desc()).offset((page - 1) * 25).limit(25)
        ).all()
        log_audit(
            actor.id,
            "READ",
            "guardian_links",
            None,
            session=store,
            reason="Guardian authority directory viewed",
        )
        return rows, total


def prepare_link(data):
    if (
        set(data)
        != {
            "guardian_id",
            "student_id",
            "relationship_kh",
            "relationship_en",
            "verification_reference",
            "verified",
        }
        or data["verified"] is not True
    ):
        raise BadRequest()
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._/-]{2,119}", data["verification_reference"]
    ):
        raise BadRequest()
    with transaction() as (store, actor):
        guardian = get_row(store, GuardianProfile, data["guardian_id"])
        student = get_row(store, StudentProfile, data["student_id"])
        if not active(guardian) or not active(student):
            raise Conflict("Choose active school profiles.")
        if _exists(
            store,
            select(GuardianLink.id).where(
                GuardianLink.guardian_id == guardian.id,
                GuardianLink.student_id == student.id,
                GuardianLink.status.in_(["pending", "active"]),
            ),
        ):
            raise Conflict(
                "This guardian/student pair already has pending or active authority."
            )
        row = GuardianLink(
            guardian_id=guardian.id,
            student_id=student.id,
            relationship_kh=data["relationship_kh"],
            relationship_en=data["relationship_en"] or None,
            verification_reference=data["verification_reference"],
        )
        store.add(row)
        store.flush()
        audit(
            store,
            actor,
            row,
            "CREATE",
            reason="Guardian verification prepared; no access granted",
        )
        return row.id, row.version


def link_scope(actor, link_id, expected_version, operation):
    if (
        actor.role != "academic_admin"
        or operation not in {"verify", "revoke"}
        or not 0 < link_id < 2**63
    ):
        return False
    with Session(db.engine) as store:
        row = store.get(GuardianLink, link_id)
        return bool(
            row
            and row.version == expected_version
            and row.status
            in ({"pending"} if operation == "verify" else {"pending", "active"})
            and (operation != "verify" or row.verification_reference is not None)
        )


def pending_link_scope(actor, link_id):
    if actor.role != "academic_admin" or not 0 < link_id < 2**63:
        return False
    with Session(db.engine) as store:
        row = store.get(GuardianLink, link_id)
        return bool(
            row and row.status == "pending" and row.verification_reference is None
        )


def review_imported_link(link_id, expected_version, reference, verified):
    if (
        not verified
        or not isinstance(reference, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{2,119}", reference)
    ):
        raise BadRequest(
            "A school verification reference and attestation are required."
        )
    with transaction() as (store, actor):
        row = get_row(store, GuardianLink, link_id)
        version_check(row, expected_version)
        if row.status != "pending" or row.verification_reference is not None:
            raise Conflict("This relationship has already been reviewed.")
        if not active(get_row(store, GuardianProfile, row.guardian_id)) or not active(
            get_row(store, StudentProfile, row.student_id)
        ):
            raise Conflict("The guardian or student profile is inactive.")
        before = snapshot(row)
        row.verification_reference = reference
        store.flush()
        audit(
            store,
            actor,
            row,
            "UPDATE",
            before,
            "Imported guardian verification prepared; no access granted",
        )
        return row.version


def read_link(link_id):
    with transaction() as (store, _):
        row = get_row(store, GuardianLink, link_id)
        return (
            row,
            get_row(store, GuardianProfile, row.guardian_id),
            get_row(store, StudentProfile, row.student_id),
        )


def confirm_link(link_id, expected_version, operation):
    with transaction(step_up_action=LINK_ACTION) as (store, actor):
        row = get_row(store, GuardianLink, link_id)
        version_check(row, expected_version)
        if operation not in {"verify", "revoke"} or row.status not in (
            {"pending"} if operation == "verify" else {"pending", "active"}
        ):
            raise Conflict("This link no longer permits the requested action.")
        before = snapshot(row)
        if operation == "verify":
            if not row.verification_reference:
                raise Conflict(
                    "Review school verification evidence before granting access."
                )
            guardian = get_row(store, GuardianProfile, row.guardian_id)
            student = get_row(store, StudentProfile, row.student_id)
            if not active(guardian) or not active(student):
                raise Conflict("The guardian or student profile is inactive.")
            row.status = "active"
            row.verified_by = actor.id
            row.verified_at = sessions.now_utc()
        else:
            row.status = "revoked"
            row.revoked_at = sessions.now_utc()
        store.flush()
        audit(
            store,
            actor,
            row,
            "UPDATE",
            before,
            "Guardian authority verified"
            if operation == "verify"
            else "Guardian authority revoked",
        )
