"""Bounded profile CSV onboarding with immutable preview and atomic revalidation."""

import csv
import hashlib
import io
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, Conflict, NotFound, RequestEntityTooLarge

from app.extensions import db
from app.models import (
    AcademicYear,
    Classroom,
    ClassSection,
    Curriculum,
    Enrollment,
    GradeLevel,
    GuardianLink,
    GuardianProfile,
    ImportJob,
    StudentProfile,
    TeacherProfile,
    User,
)
from app.security import sessions
from app.services import academic_service as academic
from app.services.audit_service import log_audit
from app.services.enrollment_service import eligible_section, validate_placement

HEADERS = {
    "students": (
        "full_name_kh",
        "full_name_en",
        "gender",
        "date_of_birth",
        "phone",
        "email",
        "class_section_code",
    ),
    "teachers": ("full_name_kh", "full_name_en", "gender", "phone", "email"),
    "parent_links": (
        "parent_name_kh",
        "parent_name_en",
        "parent_phone",
        "parent_email",
        "student_user_code",
        "relationship_kh",
        "relationship_en",
    ),
}
MAX_BYTES = 512 * 1024
MAX_ROWS = 200
PREVIEW_LIFETIME = timedelta(minutes=15)
MAX_LIVE_PREVIEWS = 3
EMAIL = re.compile(
    r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+\Z"
)
CODE = re.compile(r"[A-Z0-9][A-Z0-9-]{0,39}\Z")


class StaleImport(Conflict):
    def __init__(self, rows=None):
        super().__init__(
            "The preview is no longer valid. Review the row errors and upload a new preview; nothing was imported."
        )
        self.rows = rows


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def canonical(value):
    return unicodedata.normalize("NFC", value).strip()


def email_key(value):
    return unicodedata.normalize("NFKC", value).strip().casefold()


def parse_csv(stream, kind):
    """No database mutations, filesystem copies, dialect sniffing or log payloads."""
    if kind not in HEADERS:
        raise BadRequest("Choose a supported import type.")
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise RequestEntityTooLarge("CSV files may be at most 512 KiB.")
    try:
        text = raw.decode("utf-8-sig", errors="strict")
    except (UnicodeError, AttributeError):
        raise BadRequest(
            "Save the file as CSV UTF-8 (comma delimited), then try again."
        ) from None
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        header = next(reader, [])
        if len(header) != len(HEADERS[kind]) or set(header) != set(HEADERS[kind]):
            raise BadRequest(
                "Column headers must match the selected template exactly, without duplicates or extra columns."
            )
        rows = []
        for number, values in enumerate(reader, start=2):
            if len(rows) == MAX_ROWS:
                raise RequestEntityTooLarge("Import at most 200 data rows at a time.")
            # Preserve positional row numbers, including blank/invalid rows.
            errors = [] if len(values) == len(header) else ["Wrong number of columns."]
            data = {key: canonical(value[:1000]) for key, value in zip(header, values)}
            if any(len(value) > 1000 for value in values):
                errors.append("A cell exceeds the permitted length.")
            rows.append({"number": number, "data": data, "errors": errors})
    except csv.Error:
        raise BadRequest(
            "Malformed CSV quoting or an oversized cell. Use the CSV template."
        ) from None
    if not rows:
        raise BadRequest("The CSV must contain at least one data row.")
    return rows, hashlib.sha256(raw).hexdigest()


def _cell_errors(row, kind):
    data, errors = row["data"], row["errors"]
    parent = kind == "parent_links"
    required = (
        {
            "parent_name_kh",
            "parent_name_en",
            "student_user_code",
            "relationship_kh",
            "relationship_en",
        }
        if parent
        else {"full_name_kh", "full_name_en"}
    )
    if kind == "students":
        required |= {"date_of_birth", "class_section_code"}
    for field in HEADERS[kind]:
        value = data.get(field, "")
        maximum = (
            150
            if "name" in field
            else 254
            if "email" in field
            else 32
            if "phone" in field
            else 80
            if "relationship" in field
            else 40
            if "code" in field
            else 24
        )
        if field in required and not value:
            errors.append(f"{field}: required.")
        if len(value) > maximum:
            errors.append(f"{field}: maximum {maximum} characters.")
        if any(
            unicodedata.category(c) == "Cc"
            or c in "\ufeff\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
            for c in value
        ):
            errors.append(f"{field}: unsupported control characters.")
        if formula_trigger(value) and "phone" not in field:
            errors.append(f"{field}: spreadsheet formulas are not accepted.")
        if "email" in field and value:
            data[field] = email_key(value)
            if not EMAIL.fullmatch(data[field]) or ".." in data[field]:
                errors.append(f"{field}: use a valid email address.")
        if (
            "phone" in field
            and value
            and not re.fullmatch(r"\+?[0-9][0-9 ()-]{2,31}", value)
        ):
            errors.append(
                f"{field}: use digits, spaces, parentheses or hyphens, with an optional leading +."
            )
        if "code" in field and value and not CODE.fullmatch(value):
            errors.append(f"{field}: use an existing uppercase code.")
    birthday = data.get("date_of_birth")
    if birthday:
        try:
            parsed = date.fromisoformat(birthday)
            if parsed.isoformat() != birthday or parsed > academic.today():
                raise ValueError()
        except ValueError:
            errors.append(
                "date_of_birth: use a valid YYYY-MM-DD date that is not in the future."
            )


def _remember(dependencies, row):
    dependencies[f"{row.__tablename__}:{row.id}"] = row.version


def _duplicates(store, rows, kind):
    model = {
        "students": StudentProfile,
        "teachers": TeacherProfile,
        "parent_links": GuardianProfile,
    }[kind]
    prefix = "parent_" if kind == "parent_links" else ""
    name_fields = (
        ("parent_name_kh", "parent_name_en")
        if prefix
        else ("full_name_kh", "full_name_en")
    )
    emails, people = defaultdict(list), defaultdict(list)
    for row in rows:
        if row["errors"]:
            continue  # Invalid text, especially NUL, must never reach a SQL bind.
        data = row["data"]
        email = data.get(prefix + "email", "")
        if email:
            emails[email].append(row)
        kh, en = (data.get(key, "") for key in name_fields)
        identity = (kh, en.casefold(), data.get("date_of_birth", ""))
        if kh and en:
            people[identity].append(row)
            query = select(model.id).where(
                model.full_name_kh == kh, func.lower(model.full_name_en) == en.lower()
            )
            if kind == "students" and data.get("date_of_birth"):
                try:
                    query = query.where(
                        model.date_of_birth == date.fromisoformat(data["date_of_birth"])
                    )
                except ValueError:
                    continue
            if store.scalar(query.limit(1)):
                row["errors"].append(
                    "A matching school profile already exists. Review it and use the existing profile workflow."
                )
    for group in (*emails.values(), *people.values()):
        if len(group) > 1:
            for row in group:
                row["errors"].append(
                    "Duplicate contact email or person in this CSV. Review all matching rows."
                )
    for email, group in emails.items():
        if any(
            store.scalar(
                select(m.id).where(func.lower(func.trim(m.email)) == email).limit(1)
            )
            for m in (StudentProfile, TeacherProfile, GuardianProfile)
        ):
            for row in group:
                row["errors"].append(
                    "This contact email already exists in school profiles. Review the existing record; profiles are never merged automatically."
                )


def validate_rows(store, rows, kind, context):
    """Rebuilt from input both times; dependencies detect stale reference edits."""
    rows = [
        {
            "number": r["number"],
            "data": dict(r["data"]),
            "errors": list(r.get("errors", [])),
        }
        for r in rows
    ]
    dependencies = {}
    for row in rows:
        _cell_errors(row, kind)
    _duplicates(store, rows, kind)
    if kind == "students":
        try:
            term = academic.editable_term(store, int(context["term_id"]))
            first, end = (
                date.fromisoformat(context["first"]),
                date.fromisoformat(context["end"]),
            )
            if (
                term.program_type != "k12_khmer"
                or not term.start_date <= first < end <= term.end_exclusive
            ):
                raise ValueError()
        except (KeyError, ValueError, TypeError, NotFound, Conflict):
            for row in rows:
                row["errors"].append(
                    "Select an editable K–12 term and enrollment dates within that term."
                )
            return rows, dependencies
        _remember(dependencies, term)
        _remember(dependencies, store.get(AcademicYear, term.academic_year_id))
        groups = defaultdict(list)
        for row in rows:
            code = row["data"].get("class_section_code", "")
            if CODE.fullmatch(code):
                groups[code].append(row)
        for code, group in groups.items():
            section = store.scalar(
                select(ClassSection).where(
                    ClassSection.term_id == term.id, ClassSection.code == code
                )
            )
            try:
                if section is None:
                    raise Conflict("Class code was not found in the selected term.")
                section, _, capacity = eligible_section(store, section.id)
                if not section.default_room_id:
                    raise Conflict(
                        "Assign a default classroom before importing enrollment."
                    )
                curriculum = store.get(Curriculum, section.curriculum_id)
                for ref in (
                    section,
                    curriculum,
                    store.get(GradeLevel, curriculum.grade_level_id),
                    store.get(Classroom, section.default_room_id),
                ):
                    _remember(dependencies, ref)
                events = {first: 0}
                for start, stop in store.execute(
                    select(Enrollment.start_date, Enrollment.end_exclusive).where(
                        Enrollment.class_section_id == section.id,
                        Enrollment.start_date < end,
                        Enrollment.end_exclusive > first,
                    )
                ):
                    begin, finish = max(first, start), min(end, stop)
                    events[begin] = events.get(begin, 0) + 1
                    events[finish] = events.get(finish, 0) - 1
                occupied = 0
                for day, delta in sorted(events.items()):
                    occupied += delta
                    if day < end and occupied + len(group) > capacity:
                        raise Conflict(
                            "Combined CSV rows exceed class or classroom capacity during these dates."
                        )
                for row in group:
                    row["section_id"] = section.id
            except Conflict as exc:
                for row in group:
                    row["errors"].append(exc.description)
    elif kind == "parent_links":
        for row in rows:
            code = row["data"].get("student_user_code", "")
            if not CODE.fullmatch(code):
                continue
            match = store.execute(
                select(StudentProfile, User)
                .join(User, User.id == StudentProfile.user_id)
                .where(
                    User.user_code == code,
                    User.role == "student",
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                    StudentProfile.is_active.is_(True),
                    StudentProfile.deleted_at.is_(None),
                    StudentProfile.status == "active",
                )
            ).first()
            if not match:
                row["errors"].append(
                    "student_user_code: no active student account linked to an active student profile."
                )
            else:
                student, user = match
                _remember(dependencies, student)
                _remember(dependencies, user)
                row["student_id"] = student.id
    for row in rows:
        row["errors"] = list(dict.fromkeys(row["errors"]))
    return rows, dependencies


def expire_previews(store, now):
    """Privacy maintenance only; no school record or authorization changes."""
    return store.execute(
        update(ImportJob)
        .where(ImportJob.status == "preview", ImportJob.expires_at <= now)
        .values(status="expired", payload={})
    ).rowcount


def purge_expired_previews():
    with Session(db.engine) as store, store.begin():
        sessions.lock_security_writes(store)
        return expire_previews(store, sessions.now_utc())


def create_preview(stream, kind, context=None):
    rows, input_digest = parse_csv(stream, kind)
    context = context if kind == "students" else {}
    with academic.transaction() as (store, actor):
        now = sessions.now_utc()
        expire_previews(store, now)
        rows, dependencies = validate_rows(store, rows, kind, context or {})
        if any(r["errors"] for r in rows):
            return None, rows
        if (
            store.scalar(
                select(func.count())
                .select_from(ImportJob)
                .where(
                    ImportJob.actor_user_id == actor.id, ImportJob.status == "preview"
                )
            )
            >= MAX_LIVE_PREVIEWS
        ):
            raise Conflict(
                "You already have three open previews. Commit one or wait for its 15-minute expiry before uploading again."
            )
        payload = {
            "context": context,
            "rows": [{"number": r["number"], "data": r["data"]} for r in rows],
            "dependencies": dependencies,
        }
        if len(json.dumps(payload, ensure_ascii=False).encode()) > MAX_BYTES:
            raise RequestEntityTooLarge()
        job = ImportJob(
            actor_user_id=actor.id,
            actor_auth_version=actor.auth_version,
            kind=kind,
            input_digest=input_digest,
            payload_digest=digest(payload),
            payload=payload,
            row_count=len(rows),
            created_at=now,
            expires_at=now + PREVIEW_LIFETIME,
        )
        store.add(job)
        store.flush()
        log_audit(
            actor.id,
            "CREATE",
            "import_jobs",
            job.id,
            new_data={"kind": kind, "row_count": len(rows), "status": "preview"},
            session=store,
            reason="CSV preview prepared; no school records imported",
        )
        return job.id, rows


def job_scope(actor, job_id):
    if actor.role != "academic_admin" or not 0 < job_id < 2**63:
        return False
    with Session(db.engine) as store:
        job = store.get(ImportJob, job_id)
        return bool(
            job
            and job.actor_user_id == actor.id
            and job.actor_auth_version == actor.auth_version
        )


def _owned_job(store, actor, job_id):
    job = store.get(ImportJob, job_id)
    if (
        not job
        or job.actor_user_id != actor.id
        or job.actor_auth_version != actor.auth_version
    ):
        raise NotFound()
    return job


def read_job(job_id):
    with academic.transaction() as (store, actor):
        expire_previews(store, sessions.now_utc())
        job = _owned_job(store, actor, job_id)
        log_audit(
            actor.id,
            "READ",
            "import_jobs",
            job.id,
            session=store,
            reason="Own CSV preview or import result viewed",
        )
        return job


def _next_code(store, model, column_name, prefix):
    column = getattr(model, column_name)
    # Only numeric suffixes participate; historical/archived codes are retained.
    suffix = func.substring(column, f"^{prefix}([0-9]+)$")
    maximum = (
        store.scalar(
            select(func.max(func.cast(suffix, db.Numeric(40, 0)))).where(
                column.op("~")(f"^{prefix}[0-9]+$")
            )
        )
        or 0
    )
    value = f"{prefix}{int(maximum) + 1:03d}"
    if len(value) > 40:
        raise Conflict("The profile code range is exhausted.")
    return value


def commit_import(job_id):
    with academic.transaction() as (store, actor):
        job = _owned_job(store, actor, job_id)
        if job.status == "committed":
            return job.id  # Repeated POST cannot create a second set of records.
        now = sessions.now_utc()
        if (
            job.status != "preview"
            or not job.created_at <= now < job.expires_at
            or digest(job.payload) != job.payload_digest
        ):
            raise StaleImport()
        payload = job.payload
        rows, dependencies = validate_rows(
            store, payload["rows"], job.kind, payload["context"]
        )
        if any(r["errors"] for r in rows) or dependencies != payload["dependencies"]:
            raise StaleImport(rows)
        result = []
        for row in rows:
            data = row["data"]
            if job.kind == "parent_links":
                profile = GuardianProfile(
                    guardian_code=_next_code(
                        store, GuardianProfile, "guardian_code", "PAR-"
                    ),
                    full_name_kh=data["parent_name_kh"],
                    full_name_en=data["parent_name_en"],
                    phone=data["parent_phone"] or None,
                    email=data["parent_email"] or None,
                )
                code_field = "guardian_code"
            else:
                model, code_field, prefix = (
                    (StudentProfile, "student_code", f"STU-{academic.today().year}-")
                    if job.kind == "students"
                    else (TeacherProfile, "teacher_code", "TCH-")
                )
                profile = model(
                    **{code_field: _next_code(store, model, code_field, prefix)},
                    full_name_kh=data["full_name_kh"],
                    full_name_en=data["full_name_en"],
                    gender=data["gender"] or None,
                    phone=data["phone"] or None,
                    email=data["email"] or None,
                )
                if job.kind == "students":
                    profile.date_of_birth = date.fromisoformat(data["date_of_birth"])
            store.add(profile)
            store.flush()
            academic.audit(
                store,
                actor,
                profile,
                "CREATE",
                reason="School profile registered by CSV import",
            )
            related_id = None
            if job.kind == "students":
                first, end = (
                    date.fromisoformat(payload["context"]["first"]),
                    date.fromisoformat(payload["context"]["end"]),
                )
                validate_placement(store, profile.id, row["section_id"], first, end)
                related = Enrollment(
                    student_id=profile.id,
                    class_section_id=row["section_id"],
                    start_date=first,
                    end_exclusive=end,
                    reason="CSV school registration",
                    created_by=actor.id,
                )
            elif job.kind == "parent_links":
                related = GuardianLink(
                    guardian_id=profile.id,
                    student_id=row["student_id"],
                    relationship_kh=data["relationship_kh"],
                    relationship_en=data["relationship_en"],
                    status="pending",
                )
            else:
                related = None
            if related is not None:
                store.add(related)
                store.flush()
                related_id = related.id
                academic.audit(
                    store,
                    actor,
                    related,
                    "CREATE",
                    reason="CSV enrollment or pending guardian relationship registered",
                )
            result.append(
                {
                    "row": row["number"],
                    "profile_code": getattr(profile, code_field),
                    "profile_id": profile.id,
                    "related_id": related_id,
                    "status": "pending_verification"
                    if job.kind == "parent_links"
                    else "created",
                }
            )
        job.status, job.committed_at, job.result, job.payload = (
            "committed",
            now,
            result,
            {},
        )
        log_audit(
            actor.id,
            "BULK_IMPORT_EXECUTED",
            "import_jobs",
            job.id,
            new_data={
                "kind": job.kind,
                "row_count": job.row_count,
                "status": job.status,
            },
            session=store,
            reason="All CSV rows imported atomically; school profiles only",
        )
        store.flush()
        return job.id


def formula_trigger(text):
    probe = "".join(
        c
        for c in text
        if not c.isspace() and unicodedata.category(c) not in {"Cc", "Cf"}
    )
    return probe.startswith(("=", "+", "-", "@"))


def safe_csv_cell(value):
    text = "" if value is None else str(value)
    return "'" + text if formula_trigger(text) else text


def result_csv(job_id):
    with academic.transaction() as (store, actor):
        job = _owned_job(store, actor, job_id)
        if job.status != "committed":
            raise Conflict("Commit a valid preview before downloading its results.")
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        fields = ("row", "profile_code", "profile_id", "related_id", "status")
        writer.writerow(fields)
        for row in job.result:
            writer.writerow([safe_csv_cell(row[field]) for field in fields])
        content = output.getvalue().encode("utf-8-sig")
        log_audit(
            actor.id,
            "READ",
            "import_jobs",
            job.id,
            session=store,
            reason="Non-secret CSV summary generated for release",
        )
        return content
