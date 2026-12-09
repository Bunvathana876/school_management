"""Synthetic-only fixtures; database tests provision a private disposable cluster."""

import os
import re
import subprocess
import tempfile
from pathlib import Path

import psycopg2
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def mfa_key_file(tmp_path):
    import json

    from cryptography.fernet import Fernet

    path = tmp_path / "keys.json"
    path.write_text(
        json.dumps({"active": "test", "keys": {"test": Fernet.generate_key().decode()}})
    )
    path.chmod(0o600)
    return path


@pytest.fixture(autouse=True)
def clean_application_environment(monkeypatch):
    for key in (
        "SMS_ENV",
        "SECRET_KEY",
        "DATABASE_URL",
        "TRUSTED_HOSTS",
        "FLASK_DEBUG",
        "SMS_MFA_KEY_FILE",
    ):
        monkeypatch.delenv(key, raising=False)


class PrivatePostgres:
    def __init__(self, binary_dir: Path, work: Path):
        self.binary_dir = binary_dir
        self.work = work
        self.database = "sms_stage1"

    def connect(self, user="sms_owner", database=None):
        return psycopg2.connect(
            host=str(self.work),
            port=5432,
            dbname=database or self.database,
            user=user,
            connect_timeout=5,
        )

    def run_script(self, name, *, bootstrap=False, check=True, variables=None):
        args = [
            str(self.binary_dir / "psql"),
            "-X",
            "--no-password",
            "-h",
            str(self.work),
            "-p",
            "5432",
            "-U",
            "sms_test_admin" if bootstrap else "sms_owner",
            "-d",
            "postgres" if bootstrap else self.database,
            "-v",
            "ON_ERROR_STOP=1",
        ]
        if bootstrap:
            args += ["-v", f"sms_database={self.database}"]
        for key, value in (variables or {}).items():
            args += ["-v", f"{key}={value}"]
        result = subprocess.run(
            args + ["-f", str(ROOT / "scripts" / name)],
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        if check and result.returncode:
            pytest.fail(f"{name} failed: {result.stderr}")
        return result


@pytest.fixture(scope="session")
def postgres_cluster():
    # Deliberately ignore DATABASE_URL/PGHOST and existing clusters. No test
    # accepts a live database URL or drops an external database.
    binary_dir_value = os.environ.get("SMS_TEST_PG_BIN")
    if not binary_dir_value:
        pytest.skip(
            "Set SMS_TEST_PG_BIN to PostgreSQL 18+ binaries for isolated role tests"
        )
    binary_dir = Path(binary_dir_value).resolve()
    version = subprocess.check_output(
        [str(binary_dir / "postgres"), "--version"], text=True
    )
    major = int(re.search(r"(\d+)\.", version).group(1))
    if major < 18:
        pytest.fail("Database role acceptance tests require PostgreSQL 18+")
    with tempfile.TemporaryDirectory(prefix="sms-pg-", dir="/tmp") as directory:
        work = Path(directory)
        work.chmod(0o700)
        data = work / "data"
        init = subprocess.run(
            [
                str(binary_dir / "initdb"),
                "-D",
                str(data),
                "-U",
                "sms_test_admin",
                "--auth-local=trust",
                "--auth-host=reject",
                "--encoding=UTF8",
                "--locale=C",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=60,
        )
        if init.returncode:
            pytest.fail(f"Isolated initdb failed: {init.stderr}")
        options = f"-c listen_addresses='' -c unix_socket_directories='{work}' -c unix_socket_permissions=0700 -p 5432"
        start = subprocess.run(
            [
                str(binary_dir / "pg_ctl"),
                "-D",
                str(data),
                "-l",
                str(work / "server.log"),
                "-o",
                options,
                "-w",
                "start",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=60,
        )
        if start.returncode:
            pytest.fail(f"Isolated PostgreSQL failed to start: {start.stderr}")
        cluster = PrivatePostgres(binary_dir, work)
        try:
            cluster.run_script("init_db_roles.sql", bootstrap=True)
            yield cluster
        finally:
            stop = subprocess.run(
                [
                    str(binary_dir / "pg_ctl"),
                    "-D",
                    str(data),
                    "-m",
                    "fast",
                    "-w",
                    "stop",
                ],
                capture_output=True,
                check=False,
                text=True,
                timeout=60,
            )
            if stop.returncode:
                pytest.fail(f"Private test cluster did not stop cleanly: {stop.stderr}")


@pytest.fixture(scope="session")
def migrated_fixture(postgres_cluster):
    """Probe tables exercise SQL permissions; these are NOT domain migrations."""
    cluster = postgres_cluster
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE users (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, label text NOT NULL);
            CREATE TABLE audit_logs (id bigserial PRIMARY KEY, payload jsonb NOT NULL);
            CREATE TABLE term_results (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, label text NOT NULL);
            CREATE TABLE unreviewed_table (id bigserial PRIMARY KEY, label text);
        """)
        cursor.execute("SELECT has_table_privilege('sms_app_user', 'users', 'SELECT')")
        assert cursor.fetchone() == (False,)
    cluster.run_script("apply_runtime_grants.sql")
    return cluster


@pytest.fixture(scope="session")
def stage2_database(postgres_cluster):
    """Actual Alembic schema in a second DB, separate from Stage 1 probe tables."""
    from flask_migrate import upgrade
    from sqlalchemy.engine import URL

    from app import create_app

    cluster = PrivatePostgres(postgres_cluster.binary_dir, postgres_cluster.work)
    cluster.database = "sms_stage2"
    cluster.run_script("init_db_roles.sql", bootstrap=True)
    runtime = URL.create(
        "postgresql+psycopg2",
        username="sms_app_user",
        database=cluster.database,
        query={"host": str(cluster.work)},
    )
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": runtime})
    owner = runtime.set(username="sms_owner").render_as_string(hide_password=False)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
        with app.app_context():
            upgrade()
    yield cluster, app, owner
    with app.app_context():
        from app.extensions import db

        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def model_db(stage2_database):
    """Clean synthetic data using owner rights in our disposable socket-only DB."""
    from psycopg2 import sql

    from app.extensions import db

    cluster, app, owner = stage2_database
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute(
            sql.SQL("TRUNCATE {} RESTART IDENTITY").format(
                sql.SQL(", ").join(
                    sql.Identifier(t) for t in sorted(db.metadata.tables)
                )
            )
        )
    with app.app_context():
        yield cluster, app, owner
        db.session.remove()


@pytest.fixture
def academic_fixture(model_db):
    """Synthetic dated K12 graph with an open term and selected frozen demo policy."""
    from datetime import date, datetime, time, timezone
    from decimal import Decimal
    from types import SimpleNamespace

    from sqlalchemy import select

    from app.extensions import db
    from app.models import (
        Assessment,
        Classroom,
        ClassSection,
        Curriculum,
        CurriculumSubject,
        Enrollment,
        Gradebook,
        GradingPolicy,
        PolicySubject,
        StudentProfile,
        Subject,
        TeacherProfile,
        TeachingAssignment,
        Term,
        TimetableSlot,
        User,
    )
    from tests.test_seed_initial import seed

    seed(db.engine)

    def add(model, **values):
        row = model(**values)
        db.session.add(row)
        db.session.flush()
        return row

    admin = add(
        User,
        user_code="ACA-TEST",
        login_normalized="aca-test",
        role="academic_admin",
        password_hash="unusable-test-hash",
    )
    teacher = add(TeacherProfile, teacher_code="TCH-TEST", full_name_kh="គ្រូសាកល្បង")
    student = add(StudentProfile, student_code="STU-TEST", full_name_kh="សិស្សសាកល្បង")
    other_student = add(
        StudentProfile, student_code="STU-OTHER", full_name_kh="សិស្សសាកល្បង២"
    )
    term = db.session.scalar(select(Term))
    curriculum = db.session.scalar(select(Curriculum).order_by(Curriculum.id))
    subject = add(
        Subject, code="DEMO-MATH", name_kh="គណិតវិទ្យាសាកល្បង", name_en="Demo mathematics"
    )
    offering = add(
        CurriculumSubject, curriculum_id=curriculum.id, subject_id=subject.id
    )
    room = add(Classroom, room_code="DEMO-R1", label="Demo room", capacity=2)
    section = add(
        ClassSection,
        term_id=term.id,
        curriculum_id=curriculum.id,
        code="DEMO-C1",
        max_students=2,
        default_room_id=room.id,
    )
    enrollment = add(
        Enrollment,
        student_id=student.id,
        class_section_id=section.id,
        start_date=date(2026, 1, 1),
        end_exclusive=date(2026, 7, 1),
        reason="Synthetic test",
        created_by=admin.id,
    )
    assignment = add(
        TeachingAssignment,
        teacher_id=teacher.id,
        class_section_id=section.id,
        curriculum_subject_id=offering.id,
        start_date=term.start_date,
        end_exclusive=term.end_exclusive,
    )
    slot = add(
        TimetableSlot,
        teaching_assignment_id=assignment.id,
        classroom_id=room.id,
        weekday=0,
        start_time=time(8),
        end_time=time(9),
        start_date=term.start_date,
        end_exclusive=term.end_exclusive,
    )
    policy = db.session.scalar(select(GradingPolicy))
    policy_subject = add(
        PolicySubject,
        grading_policy_id=policy.id,
        curriculum_subject_id=offering.id,
        coefficient=Decimal(1),
    )
    assessment = add(
        Assessment,
        policy_subject_id=policy_subject.id,
        code="DEMO-EXAM",
        kind="quiz",
        name="Synthetic quiz",
        local_date=date(2026, 1, 5),
        max_score=Decimal(50),
        weight=Decimal(100),
    )
    policy.status = "frozen"
    policy.frozen_at = datetime.now(timezone.utc)
    policy.approved_by = admin.id
    db.session.flush()
    term.grading_policy_id = policy.id
    term.status = "open"
    db.session.flush()
    gradebook = add(
        Gradebook, teaching_assignment_id=assignment.id, grading_policy_id=policy.id
    )
    db.session.commit()
    return SimpleNamespace(**locals())


def make_synthetic_account(env, role="teacher", must_change=False, email=None):
    import secrets
    from types import SimpleNamespace

    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import User
    from app.security.decorators import ROLES

    if role not in ROLES:
        raise ValueError("Unknown synthetic test role")
    password = secrets.token_urlsafe(20) + "Aa1"
    with env.app.app_context(), Session(db.engine) as store, store.begin():
        code = "TEST-" + secrets.token_hex(5).upper()
        user = User(
            user_code=code,
            login_normalized=email or code,
            role=role,
            must_change_password=must_change,
        )
        user.set_password(password)
        store.add(user)
        store.flush()
        return SimpleNamespace(id=user.id, code=code, password=password)


@pytest.fixture
def synthetic_account(auth_app):
    """Make a synthetic login for any of the five roles in the disposable database."""
    from functools import partial

    return partial(make_synthetic_account, auth_app)


@pytest.fixture
def verification_client(auth_app):
    """A fresh client for the actual Flask application and authentication routes."""
    return auth_app.app.test_client()
