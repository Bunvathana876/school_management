"""Manage an isolated local PostgreSQL 18 cluster and runtime files inside frontend/.runtime/.

Never modifies SMS_Thesis_V2/ or external PostgreSQL clusters.
"""

from __future__ import annotations

import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

import argparse  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import secrets  # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path  # noqa: E402

FRONTEND_DIR = Path(__file__).resolve().parents[1]
SMS_ROOT = FRONTEND_DIR.parent / "SMS_Thesis_V2"
RUNTIME_DIR = FRONTEND_DIR / ".runtime"
PG_WORK = RUNTIME_DIR / "pg"
PG_DATA = PG_WORK / "data"
MFA_KEYS_PATH = RUNTIME_DIR / "mfa_keys.json"
CREDS_PATH = RUNTIME_DIR / "credentials.json"
ENV_PATH = FRONTEND_DIR / ".env"
DB_NAME = "sms_dev"

for path_entry in (str(Path(__file__).resolve().parent), str(FRONTEND_DIR), str(SMS_ROOT)):
    if path_entry not in sys.path:
        sys.path.insert(0, path_entry)


def find_pg_bin() -> Path:
    candidates = [
        os.environ.get("PG_BIN"),
        os.environ.get("SMS_TEST_PG_BIN"),
        "/opt/homebrew/opt/postgresql@18/bin",
        "/opt/homebrew/Cellar/postgresql@18/18.6_1/bin",
        "/usr/local/opt/postgresql@18/bin",
        "/Library/PostgreSQL/18/bin",
        "/Applications/Postgres.app/Contents/Versions/18/bin",
        "/opt/homebrew/bin",
    ]
    for raw in candidates:
        if not raw:
            continue
        directory = Path(raw)
        pg_bin = directory / "postgres"
        if not pg_bin.is_file():
            continue
        out = subprocess.check_output([str(pg_bin), "--version"], text=True)
        match = re.search(r"(\d+)\.", out)
        if match and int(match.group(1)) >= 18:
            return directory.resolve()
    raise SystemExit("PostgreSQL 18+ binaries not found. Set PG_BIN=/path/to/postgresql18/bin.")


def write_private_json(target: Path, payload: dict) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
    target.chmod(0o600)


def pg_is_running(pg_bin: Path) -> bool:
    if not PG_DATA.is_dir():
        return False
    res = subprocess.run(
        [str(pg_bin / "pg_ctl"), "-D", str(PG_DATA), "status"],
        capture_output=True,
        text=True,
        check=False,
    )
    return res.returncode == 0


def start_pg(pg_bin: Path) -> None:
    if pg_is_running(pg_bin):
        return
    options = (
        f"-c listen_addresses='' "
        f"-c unix_socket_directories='{PG_WORK}' "
        f"-c unix_socket_permissions=0700 -p 5432"
    )
    subprocess.run(
        [
            str(pg_bin / "pg_ctl"),
            "-D",
            str(PG_DATA),
            "-l",
            str(PG_WORK / "server.log"),
            "-o",
            options,
            "-w",
            "start",
        ],
        check=True,
    )


def stop_pg(pg_bin: Path) -> None:
    if not pg_is_running(pg_bin):
        return
    subprocess.run(
        [str(pg_bin / "pg_ctl"), "-D", str(PG_DATA), "-m", "fast", "-w", "stop"],
        check=True,
    )


def run_sql_script(pg_bin: Path, script_name: str, *, bootstrap: bool = False) -> None:
    args = [
        str(pg_bin / "psql"),
        "-X",
        "--no-password",
        "-h",
        str(PG_WORK),
        "-p",
        "5432",
        "-U",
        "sms_local_admin" if bootstrap else "sms_owner",
        "-d",
        "postgres" if bootstrap else DB_NAME,
        "-v",
        "ON_ERROR_STOP=1",
    ]
    if bootstrap:
        args += ["-v", f"sms_database={DB_NAME}"]
    subprocess.run(args + ["-f", str(SMS_ROOT / "scripts" / script_name)], check=True)


def runtime_url() -> str:
    from sqlalchemy.engine import URL

    return URL.create(
        "postgresql+psycopg2",
        username="sms_app_user",
        database=DB_NAME,
        query={"host": str(PG_WORK)},
    ).render_as_string(hide_password=False)


def owner_url() -> str:
    from sqlalchemy.engine import URL

    return URL.create(
        "postgresql+psycopg2",
        username="sms_owner",
        database=DB_NAME,
        query={"host": str(PG_WORK)},
    ).render_as_string(hide_password=False)


def ensure_env_and_keys() -> None:
    from cryptography.fernet import Fernet

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    RUNTIME_DIR.chmod(0o700)
    if not MFA_KEYS_PATH.is_file():
        write_private_json(
            MFA_KEYS_PATH,
            {"active": "v1", "keys": {"v1": Fernet.generate_key().decode("ascii")}},
        )
    if not ENV_PATH.is_file():
        secret = secrets.token_hex(32)
        content = (
            "SMS_ENV=development\n"
            f"SECRET_KEY={secret}\n"
            f"DATABASE_URL={runtime_url()}\n"
            "TRUSTED_HOSTS=localhost,127.0.0.1\n"
            f"SMS_MFA_KEY_FILE={MFA_KEYS_PATH}\n"
            "FRONTEND_HOST=127.0.0.1\n"
            "FRONTEND_PORT=5001\n"
        )
        fd = os.open(str(ENV_PATH), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        ENV_PATH.chmod(0o600)


def cmd_init() -> None:
    pg_bin = find_pg_bin()
    ensure_env_and_keys()
    PG_WORK.mkdir(parents=True, exist_ok=True)
    PG_WORK.chmod(0o700)

    fresh_cluster = not (PG_DATA / "PG_VERSION").is_file()
    if fresh_cluster:
        subprocess.run(
            [
                str(pg_bin / "initdb"),
                "-D",
                str(PG_DATA),
                "-U",
                "sms_local_admin",
                "--auth-local=trust",
                "--auth-host=reject",
                "--encoding=UTF8",
                "--locale=C",
            ],
            check=True,
        )

    start_pg(pg_bin)
    if fresh_cluster:
        run_sql_script(pg_bin, "init_db_roles.sql", bootstrap=True)

    from dotenv import load_dotenv
    from flask_migrate import upgrade
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.services.seed_service import seed_initial
    from frontend_app import create_frontend_app

    load_dotenv(ENV_PATH, override=True)
    os.environ["SMS_MIGRATION_DATABASE_URL"] = owner_url()
    try:
        flask_app = create_frontend_app()
        with flask_app.app_context():
            upgrade(directory=str(SMS_ROOT / "migrations"))
    finally:
        os.environ.pop("SMS_MIGRATION_DATABASE_URL", None)

    run_sql_script(pg_bin, "apply_runtime_grants.sql", bootstrap=False)

    creds = json.loads(CREDS_PATH.read_text()) if CREDS_PATH.is_file() else {"accounts": {}}
    admin_pw = creds["accounts"].get("ADM-001", {}).get("password") or (
        secrets.token_urlsafe(16) + "Aa1"
    )
    with flask_app.app_context(), Session(db.engine) as session:
        created = seed_initial(session, lambda: admin_pw, admin_code="ADM-001")
    creds["accounts"]["ADM-001"] = {
        "role": "super_admin",
        "user_code": "ADM-001",
        "password": admin_pw,
        "note": "Initial bootstrap account",
    }
    write_private_json(CREDS_PATH, creds)
    print(f"Initialized local PostgreSQL 18 cluster ({created} seed records added).")
    print(f"Credentials stored privately at: {CREDS_PATH}")


def cmd_seed_demo() -> None:
    """Seed synthetic demonstration records and publish semester 1 via real routes."""
    from dotenv import load_dotenv

    from demo_seed import publish_term, seed_records
    from frontend_app import create_frontend_app

    load_dotenv(ENV_PATH, override=True)
    creds = json.loads(CREDS_PATH.read_text()) if CREDS_PATH.is_file() else {"accounts": {}}
    creds.setdefault("accounts", {})

    term_id = seed_records(create_frontend_app(), creds)
    write_private_json(CREDS_PATH, creds)
    print("Seeded synthetic source records for all 5 roles.")

    # A separate app/transaction: publication runs through the HTTP routes so the
    # original security and academic rules decide the outcome.
    if publish_term(create_frontend_app, creds, term_id):
        print("Published DEMO semester 1 through the academic-admin workflow.")
    else:
        print("DEMO semester 1 was already published; left unchanged.")
    print(f"Credentials stored privately at: {CREDS_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Local PostgreSQL 18 manager for SMS frontend")
    parser.add_argument(
        "command",
        choices=["init", "seed-demo", "start", "stop", "status"],
        help="Database lifecycle command",
    )
    args = parser.parse_args()
    pg_bin = find_pg_bin()
    if args.command == "init":
        cmd_init()
    elif args.command == "seed-demo":
        start_pg(pg_bin)
        cmd_seed_demo()
    elif args.command == "start":
        start_pg(pg_bin)
        print("Local PostgreSQL 18 cluster is running.")
    elif args.command == "stop":
        stop_pg(pg_bin)
        print("Local PostgreSQL 18 cluster stopped.")
    elif args.command == "status":
        print("running" if pg_is_running(pg_bin) else "stopped")


if __name__ == "__main__":
    main()
