"""Credential transitions and audit commit together under the shared write lock.

Only a returned AuthResult can replace the browser token, after commit succeeds.
No service trusts a posted user ID, cookie phase, next URL or MFA flag.
"""

import hashlib
import hmac
import json
import re
import secrets
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

import pyotp
from cryptography.fernet import InvalidToken
from flask import current_app, request, url_for
from flask import session as browser_session
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from werkzeug.exceptions import ServiceUnavailable
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import ActivationToken, AuthSession, AuthThrottle, User
from app.security import sessions
from app.services.audit_service import fingerprint, log_audit

WINDOW = timedelta(minutes=15)
GENERIC_FAILURE = "Unable to sign in. Check your details or try again in 15 minutes."
PROOF_FAILURE = "Verification failed. Check your details, use a new code, or try again in 15 minutes."


@dataclass(frozen=True)
class AuthResult:
    token: str
    destination: str


@lru_cache(maxsize=1)
def _dummy_hash():
    return generate_password_hash(secrets.token_urlsafe(32), method="scrypt:32768:8:1")


def normalize_login(value):
    return unicodedata.normalize("NFKC", value).strip().casefold()


def password_error(password):
    if not isinstance(password, str) or not 15 <= len(password) <= 256:
        return "Use 15–256 characters, with uppercase, lowercase and a digit."
    if not (
        any(c.isupper() for c in password)
        and any(c.islower() for c in password)
        and any(c.isdigit() for c in password)
    ):
        return "Include uppercase, lowercase and a digit."
    # Small local common-password list, not a claim of breached-password coverage.
    common = {
        "password123456789",
        "password12345678",
        "password1234567!",
        "qwerty1234567890",
        "changeme123456789",
    }
    if password.casefold() in common:
        return "Choose a less predictable password."
    return None


@contextmanager
def _transaction():
    with Session(db.engine, expire_on_commit=False) as store, store.begin():
        sessions.lock_security_writes(store)
        yield store, sessions.now_utc()


def _attempt(store, now, purpose, value, limit):
    bucket = fingerprint(value, "auth-throttle:" + purpose)
    counter = store.get(AuthThrottle, bucket)
    if counter is None:
        store.add(AuthThrottle(bucket=bucket, window_started_at=now, attempts=1))
        return True
    if now < counter.window_started_at:
        return False
    if now - counter.window_started_at >= WINDOW:
        counter.window_started_at, counter.attempts = now, 1
        return True
    if counter.attempts >= limit:
        return False
    counter.attempts += 1
    return True


def _source_attempt(store, now):
    # Proxy headers are intentionally ignored, consistent with the guard.
    return _attempt(store, now, "source", request.remote_addr or "local", 30)


def _event(store, action, user=None, record=None):
    log_audit(
        user.id if user else None,
        action,
        "auth_sessions",
        record.id if record else None,
        new_data={"phase": record.phase} if record else None,
        session=store,
        reason="Authentication transition or verification attempt",
    )


def _context(store, now, phases):
    digest = sessions.token_digest(browser_session.get(sessions.TOKEN_KEY))
    record = (
        store.scalar(select(AuthSession).where(AuthSession.token_digest == digest))
        if digest
        else None
    )
    user = store.get(User, record.user_id) if record else None
    if (
        not record
        or sessions.validate_record(
            record, user, now, request.headers.get("User-Agent", "")
        )
        or sessions.required_phase(record, user) not in phases
    ):
        raise sessions.SessionRejected("phase")
    return user, record


def _destination(phase, user):
    return url_for(
        "auth.change_password"
        if phase == "pending_password"
        else ("auth.mfa_verify" if user.mfa_enabled else "auth.mfa_setup")
        if phase == "pending_mfa"
        else "auth.dashboard"
    )


def _issue(
    store, user, now, old=None, *, mfa_at=None, proof_digest=None, destination=None
):
    phase = (
        "pending_password"
        if user.must_change_password
        else (
            "pending_mfa"
            if (user.role in sessions.ADMIN_ROLES or user.mfa_enabled)
            and mfa_at is None
            else "full"
        )
    )
    if old:
        old.revoked_at = now
        old.pending_encrypted_secret = old.pending_key_version = (
            old.enrollment_expires_at
        ) = None
    token = secrets.token_urlsafe(32)
    record = AuthSession(
        user_id=user.id,
        token_digest=sessions.token_digest(token),
        phase=phase,
        auth_version=user.auth_version,
        issued_at=now,
        password_verified_at=old.password_verified_at if old else now,
        last_seen_at=now,
        absolute_expires_at=old.absolute_expires_at
        if old
        else now + sessions.ABSOLUTE_LIMIT,
        ua_fingerprint=fingerprint(request.headers.get("User-Agent", ""), "ua"),
        mfa_verified_at=mfa_at,
        step_up_verified_at=now if proof_digest else None,
        step_up_action_digest=proof_digest,
    )
    store.add(record)
    store.flush()
    return AuthResult(token, destination or _destination(phase, user)), record


def login(identifier, password):
    if (
        not isinstance(identifier, str)
        or not 1 <= len(identifier) <= 254
        or not isinstance(password, str)
        or not 1 <= len(password) <= 256
    ):
        return None
    with _transaction() as (store, now):
        if not _source_attempt(store, now):
            return None
        normalized = normalize_login(identifier)
        matches = store.scalars(
            select(User)
            .where(
                or_(
                    User.login_normalized == normalized,
                    func.lower(User.user_code) == normalized,
                )
            )
            .limit(2)
        ).all()
        user = matches[0] if len(matches) == 1 else None
        valid = (
            user.check_password(password)
            if user
            else check_password_hash(_dummy_hash(), password)
        )
        if (
            not user
            or not user.is_active
            or user.deleted_at is not None
            or (user.locked_until and now < user.locked_until)
        ):
            _event(store, "LOGIN_FAILED", user)
            return None
        if user.locked_until and now >= user.locked_until:
            user.failed_login_attempts, user.locked_until = 0, None
        temporary = store.scalar(
            select(ActivationToken).where(
                ActivationToken.user_id == user.id,
                ActivationToken.credential_fingerprint
                == hashlib.sha256(user.password_hash.encode()).hexdigest(),
            )
        )
        if temporary is not None:
            valid = valid and (
                user.must_change_password
                and temporary.auth_version == user.auth_version
                and temporary.consumed_at is None
                and temporary.revoked_at is None
                and temporary.created_at <= now < temporary.expires_at
                and hmac.compare_digest(
                    temporary.token_digest,
                    hashlib.sha256(password.encode()).hexdigest(),
                )
            )
        if not valid:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = now + WINDOW
            _event(store, "LOGIN_FAILED", user)
            return None
        user.failed_login_attempts, user.locked_until = 0, None
        if temporary is not None:
            temporary.consumed_at = now
        # Revoke the browser's former identity if one exists (login fixation).
        digest = sessions.token_digest(browser_session.get(sessions.TOKEN_KEY))
        old = (
            store.scalar(select(AuthSession).where(AuthSession.token_digest == digest))
            if digest
            else None
        )
        if old and old.revoked_at is None:
            old.revoked_at = now
            old.pending_encrypted_secret = old.pending_key_version = (
                old.enrollment_expires_at
            ) = None
        store.flush()
        store.refresh(user)
        result, record = _issue(store, user, now)
        _event(store, "LOGIN_SUCCESS", user, record)
        return result


def change_password(current_password, new_password):
    error = password_error(new_password)
    if error:
        return None, error
    with _transaction() as (store, now):
        user, old = _context(store, now, {"pending_password", "full"})
        if not _source_attempt(store, now) or not _attempt(
            store, now, "password", str(user.id), 5
        ):
            return None, PROOF_FAILURE
        if not user.check_password(current_password) or user.check_password(
            new_password
        ):
            _event(store, "PASSWORD_CHANGE_FAILED", user, old)
            return (
                None,
                "Check your current password and choose a different new password.",
            )
        user.set_password(new_password)
        user.must_change_password = False
        user.failed_login_attempts, user.locked_until = 0, None
        store.flush()
        store.refresh(
            user
        )  # DB trigger increments auth_version, invalidating every old token.
        result, record = _issue(store, user, now, old)
        _event(store, "PASSWORD_CHANGED", user, record)
        return result, None


def _keys():
    ring = current_app.extensions.get("sms_mfa_keys")
    if ring is None:
        raise ServiceUnavailable()
    return ring


def _encrypt(secret, context):
    active, keys = _keys()
    return keys[active].encrypt(json.dumps([context, secret]).encode()), active


def _decrypt(ciphertext, version, context):
    _, keys = _keys()
    try:
        payload = json.loads(keys[version].decrypt(ciphertext))
        if (
            not isinstance(payload, list)
            or len(payload) != 2
            or payload[0] != context
            or not re.fullmatch(r"[A-Z2-7]{32}", payload[1])
        ):
            raise ValueError
        return payload[1]
    except (KeyError, InvalidToken, ValueError, TypeError):
        raise ServiceUnavailable() from None


def enrollment_secret(*, begin=False):
    with _transaction() as (store, now):
        user, record = _context(store, now, {"pending_mfa"})
        if user.mfa_enabled:
            raise sessions.SessionRejected("phase")
        if record.enrollment_expires_at and now < record.enrollment_expires_at:
            return _decrypt(
                record.pending_encrypted_secret,
                record.pending_key_version,
                f"pending:{user.id}:{record.id}",
            )
        if not begin:
            return None
        if not _source_attempt(store, now) or not _attempt(
            store, now, "enroll", str(user.id), 5
        ):
            return None
        secret = pyotp.random_base32()
        record.pending_encrypted_secret, record.pending_key_version = _encrypt(
            secret, f"pending:{user.id}:{record.id}"
        )
        record.enrollment_expires_at = min(
            now + timedelta(minutes=10), record.absolute_expires_at
        )
        _event(store, "MFA_SETUP_STARTED", user, record)
        return secret


def _accepted_step(user, secret, code, now):
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        return None
    current = int(now.timestamp()) // 30
    totp = pyotp.TOTP(secret)
    for step in (current, current - 1, current + 1):
        if step > (
            user.mfa_last_accepted_step
            if user.mfa_last_accepted_step is not None
            else -1
        ) and hmac.compare_digest(totp.at(step * 30), code):
            return step
    return None


def verify_mfa(code, *, enroll=False):
    with _transaction() as (store, now):
        user, old = _context(store, now, {"pending_mfa"})
        if not _source_attempt(store, now) or not _attempt(
            store, now, "totp", str(user.id), 5
        ):
            return None
        if enroll:
            if (
                user.mfa_enabled
                or not old.enrollment_expires_at
                or now >= old.enrollment_expires_at
            ):
                _event(store, "MFA_FAILED", user, old)
                return None
            secret = _decrypt(
                old.pending_encrypted_secret,
                old.pending_key_version,
                f"pending:{user.id}:{old.id}",
            )
        else:
            if not user.mfa_enabled:
                _event(store, "MFA_FAILED", user, old)
                return None
            secret = _decrypt(
                user.encrypted_mfa_secret, user.mfa_key_version, f"user:{user.id}"
            )
        step = _accepted_step(user, secret, code, now)
        if step is None:
            _event(store, "MFA_FAILED", user, old)
            return None
        user.mfa_last_accepted_step = step
        if enroll:
            user.encrypted_mfa_secret, user.mfa_key_version = _encrypt(
                secret, f"user:{user.id}"
            )
            user.mfa_enabled = True
        store.flush()
        store.refresh(user)
        result, record = _issue(store, user, now, old, mfa_at=now)
        _event(store, "MFA_ENABLED" if enroll else "MFA_VERIFIED", user, record)
        return result


def confirmation_url(record):
    endpoint, args = record.confirmation_endpoint, record.confirmation_view_args
    view = current_app.view_functions.get(endpoint)
    if (
        not endpoint
        or not isinstance(args, dict)
        or getattr(view, "_sms_access", None) != "full"
        or not getattr(view, "_sms_roles", None)
    ):
        return None
    if not any(
        "GET" in r.methods and set(r.arguments) == set(args)
        for r in current_app.url_map.iter_rules(endpoint)
    ):
        return None
    destination = url_for(endpoint, **args)
    return (
        destination
        if destination.startswith("/")
        and not destination.startswith("//")
        and "\\" not in destination
        else None
    )


def step_up(password, code):
    with _transaction() as (store, now):
        user, old = _context(store, now, {"full"})
        destination = confirmation_url(old)
        if (
            not destination
            or not old.challenge_expires_at
            or now >= old.challenge_expires_at
        ):
            return None
        if not _source_attempt(store, now) or not _attempt(
            store, now, "password", str(user.id), 5
        ):
            return None
        valid_password = user.check_password(password)
        step = None
        if user.mfa_enabled:
            if not _attempt(store, now, "totp", str(user.id), 5):
                return None
            secret = _decrypt(
                user.encrypted_mfa_secret, user.mfa_key_version, f"user:{user.id}"
            )
            step = _accepted_step(user, secret, code, now)
        if not valid_password or (user.mfa_enabled and step is None):
            _event(store, "STEP_UP_FAILED", user, old)
            return None
        if step is not None:
            user.mfa_last_accepted_step = step
        result, record = _issue(
            store,
            user,
            now,
            old,
            mfa_at=now if user.mfa_enabled else None,
            proof_digest=old.pending_action_digest,
            destination=destination,
        )
        _event(store, "STEP_UP_VERIFIED", user, record)
        return result


def logout():
    with _transaction() as (store, now):
        user, record = _context(store, now, {"pending_password", "pending_mfa", "full"})
        record.revoked_at = now
        record.pending_encrypted_secret = record.pending_key_version = (
            record.enrollment_expires_at
        ) = None
        _event(store, "LOGOUT", user, record)


# Stage 4 administration. School profiles remain read-only identity projections;
# no grade/attendance/guardian authority mutation belongs to this service.

ADMIN_PAGE_SIZE = 25
ADMIN_ACTION = "admin.account.confirm"


def _admin_read():
    return sessions.authorized_transaction(
        "super_admin", object_check=lambda actor, store: True
    )


def account_projection():
    from app.models import GuardianProfile, StudentProfile, TeacherProfile

    return (
        select(
            User.id,
            User.user_code,
            User.login_normalized,
            User.role,
            User.is_active,
            User.deleted_at,
            User.must_change_password,
            User.mfa_enabled,
            User.auth_version.label("version"),
            func.coalesce(
                StudentProfile.full_name_kh,
                TeacherProfile.full_name_kh,
                GuardianProfile.full_name_kh,
            ).label("full_name_kh"),
            func.coalesce(
                StudentProfile.full_name_en,
                TeacherProfile.full_name_en,
                GuardianProfile.full_name_en,
            ).label("full_name_en"),
        )
        .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
        .outerjoin(TeacherProfile, TeacherProfile.user_id == User.id)
        .outerjoin(GuardianProfile, GuardianProfile.user_id == User.id)
    )


def list_accounts(*, q="", role="", is_active="", page=1):
    from werkzeug.exceptions import BadRequest

    from app.security.decorators import ROLES

    if (
        len(q) > 100
        or role not in ROLES | {""}
        or is_active not in {"", "true", "false"}
        or type(page) is not int
        or not 1 <= page <= 100000
    ):
        raise BadRequest()
    query = account_projection()
    if q:
        pattern = (
            "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        )
        query = query.where(
            or_(
                *(
                    column.ilike(pattern, escape="\\")
                    for column in (
                        query.selected_columns.user_code,
                        query.selected_columns.full_name_kh,
                        query.selected_columns.full_name_en,
                    )
                )
            )
        )
    if role:
        query = query.where(User.role == role)
    if is_active:
        query = query.where(User.is_active.is_(is_active == "true"))
    with _admin_read() as (store, actor):
        count = store.scalar(select(func.count()).select_from(query.subquery()))
        rows = (
            store.execute(
                query.order_by(User.id)
                .limit(ADMIN_PAGE_SIZE)
                .offset((page - 1) * ADMIN_PAGE_SIZE)
            )
            .mappings()
            .all()
        )
        log_audit(
            actor.id,
            "READ",
            "users",
            None,
            session=store,
            reason="Account directory viewed",
        )
        return rows, count


def account_exists(actor, user_id):
    if actor.role != "super_admin":
        return False
    with Session(db.engine) as store:
        return store.get(User, user_id) is not None


def get_account(user_id):
    from werkzeug.exceptions import NotFound

    with sessions.authorized_transaction(
        "super_admin",
        object_check=lambda actor, store: store.get(User, user_id) is not None,
    ) as (store, _actor):
        row = (
            store.execute(account_projection().where(User.id == user_id))
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise NotFound()
        return row


def action_owned(actor, action_id):
    from app.models import AdminAction

    if actor.role != "super_admin":
        return False
    with Session(db.engine) as store:
        proposal = store.get(AdminAction, action_id)
        return bool(
            proposal
            and proposal.actor_user_id == actor.id
            and proposal.actor_auth_version == actor.auth_version
        )


def _validate_admin_payload(kind, payload):
    from werkzeug.exceptions import BadRequest

    from app.forms.admin_super import REASONS
    from app.security.decorators import ROLES

    required = {
        "create_user": {"role", "login_email", "verified"},
        "update_user": {"role", "is_active", "reason"},
        "reset_password": {"verified"},
    }
    if (
        kind not in required
        or not isinstance(payload, dict)
        or set(payload) != required[kind]
    ):
        raise BadRequest("Invalid account operation.")
    if kind in {"create_user", "update_user"} and payload["role"] not in ROLES:
        raise BadRequest("Invalid role.")
    if kind in {"create_user", "reset_password"} and payload["verified"] is not True:
        raise BadRequest("Identity verification is required.")
    if kind == "create_user":
        email = payload["login_email"]
        if (
            not isinstance(email, str)
            or len(email) > 254
            or len(normalize_login(email)) > 254
            or (email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email))
        ):
            raise BadRequest("Invalid account email.")
    if kind == "update_user" and (
        type(payload["is_active"]) is not bool
        or payload["reason"] not in set(REASONS) - {"provision", "reset"}
    ):
        raise BadRequest("Invalid status or reason.")


def _validate_target(store, actor, kind, payload, target_id, expected_version):
    from werkzeug.exceptions import Conflict, NotFound, UnprocessableEntity

    from app.models import GuardianProfile, StudentProfile, TeacherProfile

    if kind == "create_user":
        if target_id is not None or expected_version is not None:
            raise UnprocessableEntity("New accounts must not target another account.")
        email = normalize_login(payload["login_email"])
        if email and store.scalar(
            select(User.id).where(User.login_normalized == email)
        ):
            raise Conflict("That account identifier is already in use.")
        return None
    user = store.get(User, target_id)
    if user is None:
        raise NotFound()
    if type(expected_version) is not int or user.auth_version != expected_version:
        raise Conflict(
            "The account changed. Review its current details and start again."
        )
    if kind == "reset_password":
        if not user.is_active or user.deleted_at is not None:
            raise UnprocessableEntity(
                "Reactivate the account before resetting its password."
            )
        if user.id == actor.id:
            raise UnprocessableEntity("Use Change password for your own account.")
    else:
        role, active = payload["role"], payload["is_active"]
        if user.role == role and user.is_active == active:
            raise UnprocessableEntity("There are no changes to apply.")
        if (
            user.role == "super_admin"
            and user.is_active
            and (role != "super_admin" or not active)
        ):
            survivor = store.scalar(
                select(User.id)
                .where(
                    User.role == "super_admin",
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                    User.id != user.id,
                )
                .limit(1)
            )
            if survivor is None:
                raise Conflict(
                    "The last active super administrator must remain active."
                )
        for model, required_role in (
            (StudentProfile, "student"),
            (TeacherProfile, "teacher"),
            (GuardianProfile, "parent"),
        ):
            if role != required_role and store.scalar(
                select(model.id).where(model.user_id == user.id).limit(1)
            ):
                raise UnprocessableEntity(
                    "This role conflicts with a linked school profile. Use the reviewed profile-conversion process."
                )
    return user


def prepare_admin_action(kind, payload, *, target_id=None, expected_version=None):
    from werkzeug.exceptions import TooManyRequests

    from app.models import AdminAction

    _validate_admin_payload(kind, payload)
    with sessions.authorized_transaction(
        "super_admin", object_check=lambda actor, store: True
    ) as (store, actor):
        now = sessions.now_utc()
        if not _attempt(store, now, "admin-prepare", str(actor.id), 30):
            raise TooManyRequests()
        _validate_target(store, actor, kind, payload, target_id, expected_version)
        proposal = AdminAction(
            actor_user_id=actor.id,
            actor_auth_version=actor.auth_version,
            kind=kind,
            target_user_id=target_id,
            expected_version=expected_version,
            payload=dict(payload),
            created_at=now,
            expires_at=now + timedelta(minutes=10),
        )
        store.add(proposal)
        store.flush()
        log_audit(
            actor.id,
            "ADMIN_ACTION_PREPARED",
            "admin_actions",
            proposal.id,
            new_data={"kind": kind},
            session=store,
            reason="Account action prepared for fresh authentication and confirmation",
        )
        return proposal.id


def get_admin_action(action_id):
    from app.models import AdminAction

    with sessions.authorized_transaction(
        "super_admin",
        object_check=lambda actor, store: (
            (p := store.get(AdminAction, action_id)) is not None
            and p.actor_user_id == actor.id
            and p.actor_auth_version == actor.auth_version
        ),
    ) as (store, _actor):
        proposal = store.get(AdminAction, action_id)
        target = (
            store.execute(
                account_projection().where(User.id == proposal.target_user_id)
            )
            .mappings()
            .one_or_none()
            if proposal.target_user_id
            else None
        )
        return proposal, target


def _next_user_code(store, role, now):
    from zoneinfo import ZoneInfo

    prefix = {
        "super_admin": "ADM",
        "academic_admin": "ADM",
        "teacher": "TCH",
        "student": "STU",
        "parent": "PAR",
    }[role]
    if role == "student":
        prefix += "-" + str(now.astimezone(ZoneInfo("Asia/Phnom_Penh")).year)
    pattern = "^" + prefix + r"-[0-9]+$"
    # The shared domain write lock serializes allocation. Soft deletion keeps
    # historic codes in this maximum; uniqueness is enforced by PostgreSQL too.
    codes = store.scalars(select(User.user_code).where(User.user_code.op("~")(pattern)))
    number = max((int(code.rsplit("-", 1)[1]) for code in codes), default=0) + 1
    code = f"{prefix}-{number:03d}"
    if len(code) > 40:
        from werkzeug.exceptions import Conflict

        raise Conflict("The account code range is exhausted.")
    return code


def _account_audit_fields(user):
    return {
        "user_code": user.user_code,
        "role": user.role,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
        "deleted_at": user.deleted_at,
    }


def _revoke_account_access(store, user_id, now):
    # Never modify an already revoked server session (database history guard).
    for row in store.scalars(
        select(AuthSession).where(
            AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)
        )
    ):
        row.revoked_at = now
        row.pending_encrypted_secret = row.pending_key_version = (
            row.enrollment_expires_at
        ) = None
    for row in store.scalars(
        select(ActivationToken).where(
            ActivationToken.user_id == user_id, ActivationToken.revoked_at.is_(None)
        )
    ):
        row.revoked_at = now


def execute_admin_action(action_id):
    from werkzeug.exceptions import Conflict

    from app.forms.admin_super import REASONS
    from app.models import AdminAction

    result = None
    with sessions.authorized_transaction(
        "super_admin",
        step_up_action=ADMIN_ACTION,
        object_check=lambda actor, store: (
            (p := store.get(AdminAction, action_id)) is not None
            and p.actor_user_id == actor.id
            and p.actor_auth_version == actor.auth_version
        ),
    ) as (store, actor):
        proposal = store.get(AdminAction, action_id)
        now = sessions.now_utc()
        if (
            proposal.executed_at is not None
            or not proposal.created_at <= now < proposal.expires_at
        ):
            raise Conflict(
                "This confirmation was used or expired. Start again from the account directory."
            )
        payload, kind = proposal.payload, proposal.kind
        _validate_admin_payload(kind, payload)
        user = _validate_target(
            store,
            actor,
            kind,
            payload,
            proposal.target_user_id,
            proposal.expected_version,
        )
        before = _account_audit_fields(user) if user else None
        temporary_password = None
        if kind == "create_user":
            code = _next_user_code(store, payload["role"], now)
            user = User(
                user_code=code,
                login_normalized=payload["login_email"] or code,
                role=payload["role"],
                is_active=True,
                must_change_password=True,
            )
            store.add(user)
        if kind in {"create_user", "reset_password"}:
            if kind == "reset_password":
                _revoke_account_access(store, user.id, now)
            temporary_password = secrets.token_urlsafe(24) + "Aa1"
            user.set_password(temporary_password)
            user.must_change_password = True
            user.failed_login_attempts, user.locked_until = 0, None
            store.flush()
            store.refresh(user)
            store.add(
                ActivationToken(
                    user_id=user.id,
                    created_by=actor.id,
                    purpose="activate" if kind == "create_user" else "reset",
                    token_digest=hashlib.sha256(
                        temporary_password.encode()
                    ).hexdigest(),
                    credential_fingerprint=hashlib.sha256(
                        user.password_hash.encode()
                    ).hexdigest(),
                    auth_version=user.auth_version,
                    created_at=now,
                    expires_at=now + timedelta(hours=24),
                )
            )
            action = "USER_CREATED" if kind == "create_user" else "USER_PASSWORD_RESET"
            reason = REASONS["provision" if kind == "create_user" else "reset"]
        else:
            _revoke_account_access(store, user.id, now)
            user.role, user.is_active = payload["role"], payload["is_active"]
            user.deleted_at = None if user.is_active else now
            action = "USER_UPDATED"
            reason = REASONS[payload["reason"]]
        proposal.executed_at = now
        store.flush()
        log_audit(
            actor.id,
            action,
            "users",
            user.id,
            old_data=before,
            new_data=_account_audit_fields(user),
            session=store,
            reason=reason,
        )
        result = {
            "user_code": user.user_code,
            "login_normalized": user.login_normalized,
            "temporary_password": temporary_password,
            "expires_at": now + timedelta(hours=24) if temporary_password else None,
            "signed_out": user.id == actor.id,
        }
    return result
