"""Real PostgreSQL migration lifecycle and privilege boundary tests."""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import User


def test_empty_round_trip_and_schema_parity(model_db, monkeypatch):
    _, _, owner = model_db
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    downgrade(revision="base")
    engine = create_engine(owner)
    try:
        assert inspect(engine).get_table_names() == ["alembic_version"]
        upgrade()
        with engine.connect() as connection:
            differences = compare_metadata(
                MigrationContext.configure(connection), db.metadata
            )
        assert differences == []
    finally:
        engine.dispose()


def test_populated_downgrade_preserves_history(model_db, monkeypatch):
    _, _, owner = model_db
    with Session(db.engine) as session, session.begin():
        account = User(
            user_code="ADM-TEST", login_normalized="adm-test", role="super_admin"
        )
        account.set_password("Synthetic test passphrase only")
        session.add(account)
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    with pytest.raises(Exception, match="Downgrade refuses populated schema"):
        downgrade(revision="base")
    assert db.session.query(User).count() == 1


@pytest.mark.parametrize("role", ["sms_app_user", "postgres"])
def test_migration_requires_separate_owner_identity(model_db, monkeypatch, role):
    _, _, owner = model_db
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner.replace("sms_owner", role))
    with pytest.raises(ValueError, match="sms_owner"):
        upgrade()


def test_migration_missing_owner_and_wrong_database(model_db, monkeypatch):
    _, _, owner = model_db
    monkeypatch.delenv("SMS_MIGRATION_DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="Supply SMS_MIGRATION"):
        upgrade()
    monkeypatch.setenv(
        "SMS_MIGRATION_DATABASE_URL", owner.replace("sms_stage2", "sms_other")
    )
    with pytest.raises(ValueError, match="same PostgreSQL"):
        upgrade()


def test_actual_table_grants_and_owner_separation(model_db):
    cluster, _, _ = model_db
    with cluster.connect() as conn, conn.cursor() as cursor:
        for table in db.metadata.tables:
            cursor.execute(
                "SELECT has_table_privilege('sms_app_user', %s, 'SELECT'), has_table_privilege('sms_app_user', %s, 'INSERT'), has_table_privilege('sms_app_user', %s, 'UPDATE'), has_table_privilege('sms_app_user', %s, 'DELETE'), has_table_privilege('sms_app_user', %s, 'TRUNCATE')",
                [table] * 5,
            )
            assert cursor.fetchone() == (
                True,
                True,
                table not in {"audit_logs", "term_results", "term_result_subjects"},
                False,
                False,
            )
        cursor.execute(
            "SELECT has_table_privilege('sms_app_user', 'alembic_version', 'SELECT')"
        )
        assert cursor.fetchone() == (False,)
        cursor.execute(
            "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relowner <> 'sms_owner'::regrole"
        )
        assert cursor.fetchone() == (0,)
        cursor.execute(
            "SELECT count(*) FROM pg_proc WHERE pronamespace='public'::regnamespace AND (prosecdef OR has_function_privilege('sms_app_user', oid, 'EXECUTE'))"
        )
        assert cursor.fetchone() == (0,)


def test_offline_upgrade_is_reviewable_without_live_model_types(
    model_db, monkeypatch, capsys
):
    _, _, owner = model_db
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    upgrade(sql=True)
    output = capsys.readouterr().out
    assert "CREATE TABLE users" in output
    assert "CREATE FUNCTION sms_enrollment_guard" in output
    assert "REVOKE UPDATE, DELETE, TRUNCATE" in output
    assert "app.models" not in output


def test_stage3_upgrade_preserves_stage2_data(model_db, monkeypatch):
    from app.models import AuditLog, AuthSession
    from tests.test_seed_initial import seed

    _, _, owner = model_db
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    # Seed with the current mapper, then move the same Stage-2 data through the
    # legacy schema. Current Term mappings include the later publication pointer.
    assert seed(db.engine) == 35
    before = db.session.query(User).one().password_hash
    db.session.remove()
    downgrade(revision="0001")
    upgrade()
    assert db.session.query(User).one().password_hash == before
    assert db.session.query(AuditLog).count() == 35
    assert db.session.query(AuthSession).count() == 0


def test_populated_session_downgrade_refused(model_db, monkeypatch):
    from tests.test_auth_zerotrust import issue

    _, app, owner = model_db
    identity = issue(app)
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    with pytest.raises(Exception, match="populated sessions"):
        downgrade(revision="0001")
    from app.models import AuthSession

    assert db.session.get(AuthSession, identity.session_id) is not None


def test_stage3b_upgrade_preserves_stage3a_sessions(model_db, monkeypatch):
    from app.models import AuthSession
    from tests.test_auth_zerotrust import issue

    _, app, owner = model_db
    identity = issue(app)
    before = db.session.get(AuthSession, identity.session_id)
    expected = (before.token_digest, before.phase, before.absolute_expires_at)
    db.session.remove()
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    downgrade(revision="0002")
    upgrade()
    after = db.session.get(AuthSession, identity.session_id)
    assert (after.token_digest, after.phase, after.absolute_expires_at) == expected
    assert after.pending_encrypted_secret is None


def test_stage3b_downgrade_refuses_attempt_history(model_db, monkeypatch):
    from datetime import datetime, timezone

    from app.models import AuthThrottle

    _, _, owner = model_db
    with Session(db.engine) as store, store.begin():
        store.add(
            AuthThrottle(
                bucket="a" * 64,
                attempts=1,
                window_started_at=datetime.now(timezone.utc),
            )
        )
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    with pytest.raises(Exception, match="populated authentication state"):
        downgrade(revision="0002")
    assert db.session.query(AuthThrottle).count() == 1


def test_stage4_upgrade_preserves_prior_identity_and_session(model_db, monkeypatch):
    from app.models import AuthSession
    from tests.test_auth_zerotrust import issue

    _, app, owner = model_db
    identity = issue(app)
    before = db.session.get(AuthSession, identity.session_id)
    digest = before.token_digest
    password_hash = db.session.get(User, identity.user_id).password_hash
    db.session.remove()
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    downgrade(revision="0003")
    upgrade()
    assert db.session.get(AuthSession, identity.session_id).token_digest == digest
    assert db.session.get(User, identity.user_id).password_hash == password_hash


def test_stage4_downgrade_preserves_administration_history(model_db, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from app.models import AdminAction
    from tests.test_auth_zerotrust import issue

    _, app, owner = model_db
    identity = issue(app, role="super_admin")
    now = datetime.now(timezone.utc)
    with Session(db.engine) as store, store.begin():
        store.add(
            AdminAction(
                actor_user_id=identity.user_id,
                actor_auth_version=1,
                kind="create_user",
                payload={"role": "teacher", "login_email": "", "verified": True},
                created_at=now,
                expires_at=now + timedelta(minutes=10),
            )
        )
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    with pytest.raises(Exception, match="populated administration history"):
        downgrade(revision="0003")
    assert db.session.query(AdminAction).count() == 1


def test_stage5a_upgrade_backfills_names_without_rewriting_history(
    academic_fixture, model_db, monkeypatch
):
    from app.models import ClassSection

    f = academic_fixture
    _, _, owner = model_db
    original = (f.section.code, f.section.version, f.section.created_at)
    db.session.remove()
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    downgrade(revision="0004")
    upgrade()
    row = db.session.get(ClassSection, f.section.id)
    assert row.name_kh == original[0]
    assert (row.code, row.version, row.created_at) == original


def test_stage5a_downgrade_refuses_bilingual_history(
    academic_fixture, model_db, monkeypatch
):
    from app.models import ClassSection

    f = academic_fixture
    _, _, owner = model_db
    section_id = f.section.id
    f.section.name_kh = "ថ្នាក់សាកល្បង"
    db.session.commit()
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", owner)
    with pytest.raises(Exception, match="populated bilingual"):
        downgrade(revision="0004")
    db.session.remove()
    assert db.session.get(ClassSection, section_id).name_kh == "ថ្នាក់សាកល្បង"
