"""Real PostgreSQL role/grant acceptance using synthetic probe tables only."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import psycopg2
import pytest
from sqlalchemy import text

from app import create_app
from app.extensions import db

pytestmark = pytest.mark.postgresql


def query(cluster, statement, parameters=(), user="sms_app_user"):
    with closing(cluster.connect(user)) as conn, conn, conn.cursor() as cursor:
        cursor.execute(statement, parameters)
        return cursor.fetchall() if cursor.description else None


def test_bootstrap_and_postmigration_are_idempotent(migrated_fixture):
    pg = migrated_fixture
    row_id = query(pg, "INSERT INTO users(label) VALUES (%s) RETURNING id", ("synthetic retained history",))[0][0]
    pg.run_script("init_db_roles.sql", bootstrap=True)
    pg.run_script("apply_runtime_grants.sql")
    assert query(pg, "SELECT label FROM users WHERE id=%s", (row_id,)) == [("synthetic retained history",)]
    attributes = query(pg, """SELECT rolname, rolsuper, rolcreatedb, rolcreaterole,
        rolinherit, rolreplication, rolbypassrls FROM pg_roles
        WHERE rolname IN ('sms_owner','sms_app_user') ORDER BY rolname""")
    assert len(attributes) == 2
    assert all(row[1:] == (False,) * 6 for row in attributes)
    assert query(pg, "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database()") == [("sms_owner",)]


def test_runtime_connect_read_insert_update_and_sequence_privileges(migrated_fixture):
    pg = migrated_fixture
    synthetic_khmer = "សាកល្បង"
    row_id = query(pg, "INSERT INTO users(label) VALUES (%s) RETURNING id", (synthetic_khmer,))[0][0]
    assert query(pg, "SELECT label FROM users WHERE id=%s", (row_id,)) == [(synthetic_khmer,)]
    query(pg, "UPDATE users SET label=%s WHERE id=%s", ("updated synthetic probe", row_id))
    assert query(pg, "SELECT label FROM users WHERE id=%s", (row_id,)) == [("updated synthetic probe",)]
    assert query(pg, "SELECT has_sequence_privilege(current_user, 'users_id_seq', 'USAGE, SELECT')") == [(True,)]
    assert query(pg, "SELECT has_sequence_privilege(current_user, 'audit_logs_id_seq', 'USAGE, SELECT')") == [(True,)]


def test_audit_jsonb_append_and_snapshot_insert(migrated_fixture):
    pg = migrated_fixture
    assert query(pg, "INSERT INTO audit_logs(payload) VALUES (%s::jsonb) RETURNING payload", ('{"event":"synthetic"}',)) == [({"event": "synthetic"},)]
    assert query(pg, "INSERT INTO term_results(label) VALUES (%s) RETURNING label", ("synthetic snapshot",)) == [("synthetic snapshot",)]


@pytest.mark.parametrize("statement", [
    "UPDATE audit_logs SET payload='{}'::jsonb", "DELETE FROM audit_logs", "TRUNCATE audit_logs",
    "DELETE FROM users", "TRUNCATE users", "UPDATE term_results SET label='changed'",
    "DELETE FROM term_results", "TRUNCATE term_results",
    "ALTER TABLE users ADD COLUMN unauthorized text", "DROP TABLE users",
    "CREATE TABLE public.unauthorized(id integer)", "CREATE SCHEMA unauthorized",
    "CREATE TEMP TABLE unauthorized(id integer)", "SET ROLE sms_owner",
    "CREATE ROLE unauthorized_role", "CREATE DATABASE sms_unauthorized",
    "SELECT * FROM unreviewed_table", "SELECT nextval('unreviewed_table_id_seq')",
    "SELECT setval('users_id_seq',1)",
])
def test_runtime_denied_dangerous_privileges(migrated_fixture, statement):
    with pytest.raises(psycopg2.errors.InsufficientPrivilege):
        # autocommit allows CREATE DATABASE to reach its actual privilege check.
        with closing(migrated_fixture.connect("sms_app_user")) as conn:
            conn.autocommit = True
            with conn.cursor() as cursor:
                cursor.execute(statement)


def test_new_table_is_denied_before_and_after_grant_review(migrated_fixture):
    pg = migrated_fixture
    query(pg, "CREATE TABLE new_unreviewed_table(id bigint GENERATED ALWAYS AS IDENTITY, label text)", user="sms_owner")
    for _ in range(2):
        assert query(pg, "SELECT has_table_privilege(current_user, 'new_unreviewed_table', 'SELECT,INSERT,UPDATE,DELETE')") == [(False,)]
        assert query(pg, "SELECT has_sequence_privilege(current_user, 'new_unreviewed_table_id_seq', 'USAGE,SELECT,UPDATE')") == [(False,)]
        pg.run_script("apply_runtime_grants.sql")


def test_grants_remove_accidental_public_and_runtime_audit_rights(migrated_fixture):
    pg = migrated_fixture
    query(pg, "GRANT ALL ON audit_logs TO PUBLIC, sms_app_user", user="sms_owner")
    pg.run_script("apply_runtime_grants.sql")
    assert query(pg, "SELECT has_table_privilege('sms_app_user','audit_logs','UPDATE,DELETE,TRUNCATE')") == [(False,)]


def test_failed_grant_review_rolls_back_privilege_changes(migrated_fixture):
    pg = migrated_fixture
    # A later approved-name object that is actually a view makes the grant
    # transaction fail after earlier tables were processed. Existing grants must
    # survive the rollback unchanged.
    query(pg, "CREATE VIEW correction_requests AS SELECT id FROM users", user="sms_owner")
    try:
        result = pg.run_script("apply_runtime_grants.sql", check=False)
        assert result.returncode != 0
        assert "Approved table must be a table owned by sms_owner" in result.stderr
        assert query(pg, "SELECT has_table_privilege(current_user,'users','SELECT,INSERT,UPDATE')") == [(True,)]
        assert query(pg, "SELECT has_table_privilege(current_user,'audit_logs','UPDATE,DELETE,TRUNCATE')") == [(False,)]
    finally:
        query(pg, "DROP VIEW correction_requests", user="sms_owner")


def test_simultaneous_grant_passes_leave_audit_restricted(migrated_fixture):
    pg = migrated_fixture
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: pg.run_script("apply_runtime_grants.sql"), range(2)))
    assert all(result.returncode == 0 for result in results)
    assert query(pg, "SELECT has_table_privilege(current_user,'audit_logs','UPDATE,DELETE,TRUNCATE')") == [(False,)]


def test_unsafe_existing_role_fails_without_silently_changing_it(migrated_fixture):
    pg = migrated_fixture
    query(pg, "ALTER ROLE sms_app_user CREATEDB", user="sms_test_admin")
    try:
        result = pg.run_script("init_db_roles.sql", bootstrap=True, check=False)
        assert result.returncode != 0
        assert "unexpected elevated attributes" in result.stderr
        assert query(pg, "SELECT rolcreatedb FROM pg_roles WHERE rolname='sms_app_user'") == [(True,)]
    finally:
        query(pg, "ALTER ROLE sms_app_user NOCREATEDB", user="sms_test_admin")


def test_bootstrap_rejects_unintended_database_name(migrated_fixture):
    result = migrated_fixture.run_script("init_db_roles.sql", bootstrap=True, check=False,
                                        variables={"sms_database": "postgres"})
    assert result.returncode != 0


def test_runtime_engine_uses_the_restricted_role(migrated_fixture):
    from sqlalchemy.engine import URL
    pg = migrated_fixture
    url = URL.create("postgresql+psycopg2", username="sms_app_user", database=pg.database,
                     query={"host": str(pg.work)})
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": url})
    with app.app_context():
        assert db.session.execute(text("SELECT current_user")).scalar_one() == "sms_app_user"
        assert db.session.execute(text("SHOW server_version_num")).scalar_one().startswith("18")
        db.session.remove()
        db.engine.dispose()
