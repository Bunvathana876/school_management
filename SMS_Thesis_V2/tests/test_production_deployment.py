"""Stage 8B production boundaries and an isolated PostgreSQL restore drill."""

import gzip
import importlib
import json
import os
import secrets
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_production_wsgi_trusts_only_configured_edge(
    tmp_path, mfa_key_file, monkeypatch
):
    key = tmp_path / "signing_key"
    key.write_text(secrets.token_hex(32))
    key.chmod(0o600)
    for name, value in {
        "SMS_ENV": "production",
        "SMS_SECRET_KEY_FILE": str(key),
        "SMS_MFA_KEY_FILE": str(mfa_key_file),
        "DATABASE_URL": "postgresql+psycopg2://sms_app_user@db/sms",
        "SMS_PROXY_IP": "172.30.88.2",
        "TRUSTED_HOSTS": "school.example",
    }.items():
        monkeypatch.setenv(name, value)
    app = importlib.import_module("run").app
    assert not app.testing and not app.debug and app.config["SESSION_COOKIE_SECURE"]
    client = app.test_client()
    headers = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "192.0.2.25"}
    endpoint = "http://school.example/health"
    assert (
        client.get(
            endpoint, headers=headers, environ_overrides={"REMOTE_ADDR": "172.30.88.3"}
        ).status_code
        == 400
    )
    trusted = {"REMOTE_ADDR": "172.30.88.2"}
    assert client.get(endpoint, headers=headers, environ_overrides=trusted).json == {
        "status": "ok"
    }
    headers["X-Forwarded-For"] = "192.0.2.25, 192.0.2.26"
    assert (
        client.get(endpoint, headers=headers, environ_overrides=trusted).status_code
        == 400
    )
    headers["X-Forwarded-For"] = "192.0.2.25"
    assert (
        client.get(
            "http://wrong.example/health",
            headers=headers | {"X-Forwarded-Host": "school.example"},
            environ_overrides=trusted,
        ).status_code
        == 400
    )
    key.chmod(0o644)
    with pytest.raises(ValueError, match="private runtime signing key"):
        _ = importlib.import_module("run").app


def test_nginx_host_template_rejects_unsafe_values():
    script = ROOT / "nginx/15-sms-host-check.sh"
    for host, valid in (
        ("school.example", True),
        ("bad.example; include other.conf", False),
        ("school.example\n", False),
        ("https://school.example", False),
        ("school.example:443", False),
    ):
        result = subprocess.run(
            ["sh", str(script)],
            env=os.environ | {"SMS_PUBLIC_HOST": host},
            capture_output=True,
            check=False,
            timeout=10,
        )
        assert (result.returncode == 0) == valid


def test_compose_resolves_private_db_and_separate_secret_mounts(monkeypatch):
    docker = shutil.which("docker")
    if not docker:
        pytest.skip("Docker Compose CLI is unavailable")
    for key, value in {
        "SMS_PUBLIC_HOST": "school.example",
        "DATABASE_URL": "postgresql+psycopg2://sms_app_user@db/sms",
        "SMS_SECRETS_DIR": "/etc/sms-validation/secrets",
        "SMS_TLS_DIR": "/etc/sms-validation/tls",
    }.items():
        monkeypatch.setenv(key, value)
    outcome = subprocess.run(
        [
            docker,
            "compose",
            "--env-file",
            "/dev/null",
            "--profile",
            "operations",
            "config",
            "--format",
            "json",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    config = json.loads(outcome.stdout)
    services = config["services"]
    assert config["networks"]["backend_net"]["internal"] is True
    assert set(services["db"]["networks"]) == {"backend_net"}
    assert "ports" not in services["db"] and "ports" not in services["web"]
    assert set(services["nginx"]["networks"]) == {"edge_net"}
    assert {port["published"] for port in services["nginx"]["ports"]} == {"80", "443"}
    assert {mount["source"] for mount in services["web"]["secrets"]} == {
        "runtime_pgpass",
        "runtime_signing_key",
        "runtime_mfa_keyring",
    }
    assert {mount["source"] for mount in services["migrate"]["secrets"]} == {
        "owner_pgpass"
    }
    assert {mount["source"] for mount in services["backup"]["secrets"]} == {
        "backup_pgpass"
    }
    assert (
        services["web"]["environment"]["SMS_PROXY_IP"]
        == services["nginx"]["networks"]["edge_net"]["ipv4_address"]
    )


def test_backup_and_restore_in_private_postgres(model_db, tmp_path):
    cluster, _, _ = model_db
    app_marker = "STAGE8B-SYNTHETIC"
    with cluster.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO subjects (code, name_kh, name_en) VALUES (%s, %s, %s)",
            (app_marker, "សាកល្បង", "Synthetic backup drill"),
        )
    psql = [
        str(cluster.binary_dir / "psql"),
        "-X",
        "--no-password",
        "-h",
        str(cluster.work),
        "-p",
        "5432",
        "-v",
        "ON_ERROR_STOP=1",
    ]
    subprocess.run(
        psql
        + [
            "-U",
            "sms_test_admin",
            "-d",
            cluster.database,
            "-f",
            str(ROOT / "scripts/provision_backup_role.sql"),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    with cluster.connect(user="sms_backup") as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT has_table_privilege('subjects', 'SELECT'), has_table_privilege('subjects', 'UPDATE'), has_schema_privilege('public', 'CREATE')"
        )
        assert cur.fetchone() == (True, False, False)
    directory = tmp_path / "backup"
    directory.mkdir(mode=0o700)
    expired = directory / "school_db_2000-01-01_0000.sql.gz"
    expired.touch()
    recent = directory / "school_db_2000-01-02_0000.sql.gz"
    recent.touch()
    unrelated = directory / "do-not-remove.sql.gz"
    unrelated.touch()
    for file, days in ((expired, 31), (recent, 29), (unrelated, 40)):
        age = time.time() - days * 86400
        os.utime(file, (age, age))
    pgpass = tmp_path / "pgpass"
    pgpass.touch(mode=0o600)
    env = {
        "PATH": str(cluster.binary_dir) + ":/usr/bin:/bin",
        "PGHOST": str(cluster.work),
        "PGDATABASE": cluster.database,
        "PGUSER": "sms_backup",
        "PGPORT": "5432",
        "PGPASSFILE": str(pgpass),
        "SMS_BACKUP_DIR": str(directory),
    }
    command = ["sh", str(ROOT / "scripts/backup_db.sh")]
    blocked = subprocess.run(
        command, env=env, capture_output=True, check=False, timeout=30
    )
    assert blocked.returncode != 0 and expired.exists()
    env["SMS_BACKUP_ENCRYPTED_STORAGE"] = "1"  # Allows synthetic test output only.
    failed_dump = subprocess.run(
        command,
        env=env | {"PGDATABASE": "sms_missing_backup_test"},
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert failed_dump.returncode != 0 and "pg_dump failed" in failed_dump.stderr
    assert set(directory.iterdir()) == {expired, recent, unrelated}
    status = subprocess.run(
        command, env=env, text=True, capture_output=True, check=False, timeout=45
    )
    assert status.returncode == 0, status.stderr
    (path,) = set(directory.glob("school_db_*.sql.gz")) - {recent}
    assert not expired.exists() and recent.exists() and unrelated.exists()
    assert path.stat().st_mode & 0o077 == 0
    assert not (directory / ".sms-backup.lock").exists()
    restore_db = "sms_restore_drill"
    subprocess.run(
        psql
        + [
            "-U",
            "sms_test_admin",
            "-d",
            "postgres",
            "-c",
            "CREATE DATABASE sms_restore_drill OWNER sms_owner TEMPLATE template0",
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )
    with gzip.open(path, "rb") as source:
        result = subprocess.run(
            psql
            + ["-U", "sms_owner", "-d", restore_db, "--single-transaction", "-f", "-"],
            input=source.read(),
            capture_output=True,
            check=False,
            timeout=45,
        )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    with cluster.connect(database=restore_db) as conn, conn.cursor() as cur:
        cur.execute("SELECT code, name_kh FROM subjects WHERE code = %s", (app_marker,))
        assert cur.fetchone() == (app_marker, "សាកល្បង")
        cur.execute("SELECT version_num FROM alembic_version")
        assert cur.fetchone() == ("0010",)
