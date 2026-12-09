"""Stage 6B real PostgreSQL policy, ownership, calculation and amendment workflow."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pyotp
import pytest
from flask_migrate import downgrade
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    Assessment,
    AuditLog,
    CorrectionRequest,
    Enrollment,
    Gradebook,
    GradingPolicy,
    PolicySubject,
    StudentProfile,
    StudentScore,
    TeachingAssignment,
    Term,
)
from app.services import grading_service as service
from app.services.rules import AssessmentMark
from tests.test_admin_academic import prove
from tests.test_attendance_workflow import ctx as attendance_context
from tests.test_authentication import HTML, account, csrf, enrolled, post, sign_in

pytest_plugins = ["tests.test_authentication"]
ADMIN = "/admin/academic"


@pytest.fixture
def ctx(auth_app):
    ctx = attendance_context.__wrapped__(auth_app)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        old = store.get(GradingPolicy, ctx.ids.policy)
        policy = GradingPolicy(
            term_id=ctx.ids.term,
            policy_version=2,
            is_demo=True,
            thresholds={"A": 90, "B": 80, "C": 70, "D": 60, "E": 50, "F": 0},
            pass_threshold=Decimal(50),
            attendance_warning_threshold=Decimal(80),
            attendance_rules=old.attendance_rules,
            missing_score_rule=old.missing_score_rule,
            rounding_rule=old.rounding_rule,
            tie_rule=old.tie_rule,
            cohort_rule=old.cohort_rule,
        )
        store.add(policy)
        store.flush()
        exams = []
        offering_ids = []
        for index, old_offering in enumerate(
            store.scalars(
                select(PolicySubject)
                .where(PolicySubject.grading_policy_id == old.id)
                .order_by(PolicySubject.id)
            ).all()
        ):
            offering = PolicySubject(
                grading_policy_id=policy.id,
                curriculum_subject_id=old_offering.curriculum_subject_id,
                coefficient=Decimal(3 if index == 0 else 1),
            )
            store.add(offering)
            store.flush()
            offering_ids.append(offering.id)
            for code, maximum, weight, day in (
                [
                    ("QUIZ", 20, 20, ctx.day - timedelta(days=7)),
                    ("EXAM", 80, 80, ctx.day),
                ]
                if index == 0
                else [("ENGLISH", 100, 100, ctx.day)]
            ):
                exam = Assessment(
                    policy_subject_id=offering.id,
                    code=code,
                    name="តេស្តសាកល្បង " + code,
                    kind="quiz",
                    local_date=day,
                    max_score=Decimal(maximum),
                    weight=Decimal(weight),
                )
                store.add(exam)
                store.flush()
                exams.append(exam.id)
        policy.status = "frozen"
        policy.approved_by = ctx.admin.id
        policy.frozen_at = ctx.env.now[0]
        store.flush()
        store.get(Term, ctx.ids.term).grading_policy_id = policy.id
        ctx.policy = policy.id
        ctx.exams = exams
        ctx.offerings = offering_ids
        ctx.assignments = store.scalars(
            select(TeachingAssignment.id).order_by(TeachingAssignment.id)
        ).all()
    ctx.books = []
    for assignment in ctx.assignments:
        response = post(
            ctx.admin_client, ADMIN + "/gradebooks", {"assignment_id": assignment}
        )
        assert response.status_code == 303, response.text
        ctx.books.append(int(response.location.rsplit("/", 1)[1]))
    ctx.proof = SimpleNamespace(
        env=ctx.env, client=ctx.admin_client, user=ctx.admin, secret=ctx.secret
    )
    return ctx


def state(ctx, book=None):
    with ctx.env.app.app_context(), Session(db.engine) as store:
        b = store.get(Gradebook, book or ctx.books[0])
        scores = store.scalars(
            select(StudentScore)
            .where(StudentScore.gradebook_id == b.id)
            .order_by(StudentScore.id)
        ).all()
        return b, scores


def entry(
    ctx,
    index=0,
    score="18",
    *,
    status="recorded",
    book=None,
    client=None,
    enrollment=None,
    **changes,
):
    key = book or ctx.books[0]
    b, scores = state(ctx, key)
    exam = ctx.exams[index]
    old = next(
        (
            s
            for s in scores
            if s.assessment_id == exam
            and s.enrollment_id == (enrollment or ctx.ids.placement)
        ),
        None,
    )
    return post(
        client or ctx.client,
        f"/teacher/gradebooks/{key}?assessment={exam}",
        {
            "intent": "save",
            "expected_version": b.version,
            "marks-0-enrollment_id": enrollment or ctx.ids.placement,
            "marks-0-expected_version": old.version if old else "",
            "marks-0-status": status,
            "marks-0-score": score,
            **changes,
        },
    )


def submitted(ctx, book=None, client=None):
    key = book or ctx.books[0]
    if key == ctx.books[0]:
        assert entry(ctx, 0, "18").status_code == 303
        assert entry(ctx, 1, "64").status_code == 303
    b, _ = state(ctx, key)
    response = post(
        client or ctx.client,
        f"/teacher/gradebooks/{key}",
        {"intent": "submit", "expected_version": b.version, "confirmed": "y"},
    )
    assert response.status_code == 303, response.text
    return state(ctx, key)


def amendment(
    ctx,
    score_id,
    value="19",
    reason="Synthetic score review verified the recorded mark.",
):
    b, scores = state(ctx)
    score = next(s for s in scores if s.id == score_id)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        prior = store.scalar(
            select(CorrectionRequest.id)
            .where(
                CorrectionRequest.target_score_id == score_id,
                CorrectionRequest.status == "applied",
            )
            .order_by(CorrectionRequest.id.desc())
            .limit(1)
        )
    return post(
        ctx.admin_client,
        f"{ADMIN}/scores/{score_id}/correction",
        {
            "record_version": score.version,
            "book_version": b.version,
            "previous_correction_id": prior or "",
            "score": value,
            "reason": reason,
        },
    )


def test_calculation_examples_and_course_separation():
    subjects = [
        ([AssessmentMark("18", "20", "20"), AssessmentMark("64", "80", "80")], "3"),
        ([AssessmentMark("76", "100", "100")], "2"),
        ([AssessmentMark("90", "100", "100")], "1"),
    ]
    result = service.calculate_k12(
        subjects, list(zip("ABCDEF", (90, 80, 70, 60, 50, 0))), "50"
    )
    assert (
        result["average"] == Decimal("81.33")
        and result["letter"] == "B"
        and result["passed"]
    )
    assert result["subjects"][0] == 82
    assert service.calculate_short_course(
        [AssessmentMark("49.995", "100", "100")], "50"
    ) == {"percentage": Decimal("50.00"), "passed": True}


@pytest.mark.parametrize(
    "bad",
    [
        float("nan"),
        float("inf"),
        0.1,
        True,
        "NaN",
        "Infinity",
        "-1",
        "100.00001",
        "1e9999",
    ],
)
def test_numeric_boundaries_fail(bad):
    from werkzeug.exceptions import BadRequest

    with pytest.raises(BadRequest):
        service.number(bad, maximum=Decimal(100))


def test_teacher_draft_submit_and_approved_preview(ctx):
    response = ctx.client.get(f"/teacher/gradebooks/{ctx.books[0]}")
    assert response.status_code == 200 and "Missing" in response.text
    assert (
        ctx.other_client.get(f"/teacher/gradebooks/{ctx.books[0]}").status_code == 403
    )
    b, scores = submitted(ctx)
    assert len(scores) == 2 and b.status == "submitted"
    assert entry(ctx).status_code == 409
    assert (
        post(
            ctx.admin_client,
            f"{ADMIN}/gradebooks/{b.id}",
            {
                "expected_version": b.version,
                "operation": "approve",
                "reason": "Synthetic reviewed assessment roster.",
            },
        ).status_code
        == 303
    )
    assert (
        entry(ctx, 2, "90", book=ctx.books[2], client=ctx.other_client).status_code
        == 303
    )
    b, _ = submitted(ctx, ctx.books[2], ctx.other_client)
    assert (
        post(
            ctx.admin_client,
            f"{ADMIN}/gradebooks/{b.id}",
            {
                "expected_version": b.version,
                "operation": "approve",
                "reason": "Synthetic reviewed assessment roster.",
            },
        ).status_code
        == 303
    )
    response = ctx.admin_client.get(
        f"{ADMIN}/classes/{ctx.ids.section}/results/preview"
    )
    assert (
        response.status_code == 200
        and "84.00" in response.text
        and "Passed" in response.text
    )
    assert "unpublished" in response.text and "Demonstration" in response.text


@pytest.mark.parametrize(
    "value,status",
    [("0", "recorded"), ("20", "recorded"), ("", "missing"), ("", "absent")],
)
def test_score_states_and_range(ctx, value, status):
    assert entry(ctx, score=value, status=status).status_code == 303
    _, scores = state(ctx)
    assert (
        scores[0].score == (Decimal(value) if value else None)
        and scores[0].status == status
    )


@pytest.mark.parametrize(
    "value,status",
    [
        ("20.0001", "recorded"),
        ("-1", "recorded"),
        ("NaN", "recorded"),
        ("0", "missing"),
        ("0", "absent"),
        ("", "recorded"),
        ("", "exempt"),
    ],
)
def test_invalid_scores_fail_atomically(ctx, value, status):
    assert entry(ctx, score=value, status=status).status_code == 400
    assert state(ctx)[1] == []


def test_no_missing_submission_and_return_workflow(ctx):
    b, _ = state(ctx)
    assert (
        post(
            ctx.client,
            f"/teacher/gradebooks/{b.id}",
            {"intent": "submit", "expected_version": b.version, "confirmed": "y"},
        ).status_code
        == 409
    )
    b, _ = submitted(ctx)
    response = post(
        ctx.admin_client,
        f"{ADMIN}/gradebooks/{b.id}",
        {
            "expected_version": b.version,
            "operation": "return",
            "reason": "Please recheck the synthetic quiz entry.",
        },
    )
    assert response.status_code == 303
    b, _ = state(ctx)
    assert b.status == "returned"
    assert (
        post(
            ctx.client,
            f"/teacher/gradebooks/{b.id}",
            {"intent": "reopen", "expected_version": b.version, "confirmed": "y"},
        ).status_code
        == 303
    )
    assert entry(ctx, score="19").status_code == 303


def test_staged_override_retains_original_and_requires_fresh_proof(ctx):
    before, scores = submitted(ctx)
    score = scores[0]
    response = amendment(ctx, score.id)
    assert response.status_code == 303, response.text
    path = response.location
    assert ctx.admin_client.get(path, headers=HTML).location == "/step-up"
    assert state(ctx)[1][0].score == 18
    nonce = prove(ctx.proof, path)
    response = ctx.admin_client.post(path, data={"csrf_token": nonce, "confirmed": "y"})
    assert response.status_code == 303, response.text
    b, now = state(ctx)
    assert (
        now[0].score == 18
        and now[0].version == score.version
        and b.version > before.version
    )
    response = ctx.admin_client.get(f"{ADMIN}/gradebooks/{b.id}")
    assert "19.0000" in response.text and "Preserved original score" in response.text
    with ctx.env.app.app_context(), Session(db.engine) as store:
        event = store.scalar(
            select(AuditLog).where(AuditLog.action == "GRADE_OVERRIDE")
        )
        assert (
            event.before_data["score"] == "18.0000"
            and event.after_data["score"] == "19.0000"
        )
        assert "Synthetic score review" in event.reason
    assert (
        post(
            ctx.admin_client,
            f"{ADMIN}/gradebooks/{b.id}",
            {
                "expected_version": before.version,
                "operation": "approve",
                "reason": "Synthetic stale approval should fail.",
            },
        ).status_code
        == 409
    )


def policy_values(**changes):
    return {
        "band_A": 90,
        "band_B": 80,
        "band_C": 70,
        "band_D": 60,
        "band_E": 50,
        "band_F": 0,
        "pass_threshold": "50",
        "attendance_warning_threshold": "80",
        "edit_window_hours": 48,
        "include_excused": "y",
        **changes,
    }


def configure_draft(base):
    response = post(
        base.admin_client,
        f"{ADMIN}/terms/{base.ids.term}/policies/new",
        policy_values(),
    )
    assert response.status_code == 303, response.text
    policy_id = int(response.location.rsplit("/", 1)[1])
    with base.env.app.app_context(), Session(db.engine) as store:
        offering_ids = store.scalars(
            select(PolicySubject.curriculum_subject_id).where(
                PolicySubject.grading_policy_id == base.ids.policy
            )
        ).all()
    for i, offering_id in enumerate(offering_ids):
        with base.env.app.app_context(), Session(db.engine) as store:
            version = store.get(GradingPolicy, policy_id).version
        response = post(
            base.admin_client,
            f"{ADMIN}/policies/{policy_id}",
            {
                "policy_version": version,
                "curriculum_subject_id": offering_id,
                "coefficient": "2",
            },
        )
        assert response.status_code == 303, response.text
        with base.env.app.app_context(), Session(db.engine) as store:
            offering = store.scalar(
                select(PolicySubject).where(
                    PolicySubject.grading_policy_id == policy_id,
                    PolicySubject.curriculum_subject_id == offering_id,
                )
            )
            version = store.get(GradingPolicy, policy_id).version
            key = offering.id
        response = post(
            base.admin_client,
            f"{ADMIN}/policy-subjects/{key}/assessments/new",
            {
                "policy_version": version,
                "code": f"DEMO-{i}",
                "name": "តេស្ត សាកល្បង",
                "kind": "quiz",
                "local_date": str(base.day),
                "max_score": "50",
                "weight": "100",
            },
        )
        assert response.status_code == 303, response.text
    return policy_id


def test_full_policy_configuration_freeze_and_stale_child_guard(auth_app):
    ctx = attendance_context.__wrapped__(auth_app)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Term, ctx.ids.term).grading_policy_id = None
    key = configure_draft(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        version = store.get(GradingPolicy, key).version
    path = f"{ADMIN}/policies/{key}/{version}/freeze"
    proof = SimpleNamespace(
        env=ctx.env, client=ctx.admin_client, user=ctx.admin, secret=ctx.secret
    )
    nonce = prove(proof, path)
    assert (
        ctx.admin_client.post(
            path, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        p = store.get(GradingPolicy, key)
        assert p.status == "frozen" and p.is_demo
        assert store.get(Term, ctx.ids.term).grading_policy_id == key
        exam = store.scalar(
            select(Assessment)
            .join(PolicySubject)
            .where(PolicySubject.grading_policy_id == key)
        )
        exam_id = exam.id
    response = post(
        ctx.admin_client,
        f"{ADMIN}/assessments/{exam_id}/edit",
        {
            "policy_version": p.version,
            "expected_version": exam.version,
            "code": exam.code,
            "name": exam.name,
            "kind": exam.kind,
            "local_date": str(ctx.day),
            "max_score": "60",
            "weight": "100",
        },
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"band_A": 80},
        {"band_F": 1},
        {"pass_threshold": "NaN"},
        {"edit_window_hours": 0},
    ],
)
def test_invalid_policy_does_not_persist(ctx, change):
    with ctx.env.app.app_context(), Session(db.engine) as store:
        count = store.query(GradingPolicy).count()
    response = post(
        ctx.admin_client,
        f"{ADMIN}/terms/{ctx.ids.term}/policies/new",
        policy_values(**change),
    )
    assert response.status_code in (400, 409, 422)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(GradingPolicy).count() == count


def test_policy_weights_and_stale_freeze(auth_app):
    ctx = attendance_context.__wrapped__(auth_app)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Term, ctx.ids.term).grading_policy_id = None
    key = configure_draft(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        policy = store.get(GradingPolicy, key)
        v = policy.version
        exam = store.scalar(
            select(Assessment)
            .join(PolicySubject)
            .where(PolicySubject.grading_policy_id == key)
        )
        eid = exam.id
    path = f"{ADMIN}/policies/{key}/{v}/freeze"
    nonce = prove(
        SimpleNamespace(
            env=ctx.env, client=ctx.admin_client, user=ctx.admin, secret=ctx.secret
        ),
        path,
    )
    data = {
        "policy_version": v,
        "expected_version": exam.version,
        "code": exam.code,
        "name": exam.name,
        "kind": "quiz",
        "local_date": str(ctx.day),
        "max_score": "50",
        "weight": "90",
    }
    assert (
        post(ctx.admin_client, f"{ADMIN}/assessments/{eid}/edit", data).status_code
        == 303
    )
    assert (
        ctx.admin_client.post(
            path, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 409
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        v = store.get(GradingPolicy, key).version
    path = f"{ADMIN}/policies/{key}/{v}/freeze"
    nonce = prove(
        SimpleNamespace(
            env=ctx.env, client=ctx.admin_client, user=ctx.admin, secret=ctx.secret
        ),
        path,
    )
    assert (
        ctx.admin_client.post(
            path, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 409
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(GradingPolicy, key).status == "draft"


@pytest.mark.parametrize("role", ["super_admin", "academic_admin", "student", "parent"])
def test_wrong_roles_and_csrf(ctx, role):
    if role in ("super_admin", "academic_admin"):
        _, client, _ = enrolled(ctx.env, role)
    else:
        client, _ = sign_in(ctx.env, account(ctx.env, role))
    assert client.get(f"/teacher/gradebooks/{ctx.books[0]}").status_code == 403
    if role != "academic_admin":
        for path in (
            ADMIN + "/grading",
            ADMIN + "/gradebooks",
            f"{ADMIN}/classes/{ctx.ids.section}/results/preview",
            f"{ADMIN}/policies/{ctx.policy}",
        ):
            assert client.get(path).status_code == 403
    assert (
        ctx.client.post(
            f"/teacher/gradebooks/{ctx.books[0]}", data={"intent": "save"}
        ).status_code
        == 400
    )
    assert (
        ctx.env.app.test_client()
        .get("/teacher/gradebooks", headers=HTML)
        .location.startswith("/login")
    )


def test_foreign_duplicate_missing_roster_and_stale_versions(ctx):
    assert (
        entry(ctx, **{"marks-0-enrollment_id": ctx.ids.foreign_placement}).status_code
        == 409
    )
    b, _ = state(ctx)
    assert (
        post(
            ctx.client,
            f"/teacher/gradebooks/{b.id}",
            {"intent": "save", "expected_version": b.version},
        ).status_code
        == 409
    )
    assert (
        entry(
            ctx,
            **{
                "marks-1-enrollment_id": ctx.ids.placement,
                "marks-1-status": "recorded",
                "marks-1-score": "10",
            },
        ).status_code
        == 409
    )
    assert entry(ctx).status_code == 303
    assert entry(ctx, expected_version=b.version).status_code == 409
    assert entry(ctx, **{"marks-0-expected_version": 999}).status_code == 403
    assert (
        ctx.client.get(
            f"/teacher/gradebooks/{b.id}?assessment={ctx.exams[2]}"
        ).status_code
        == 403
    )
    assert ctx.client.get("/teacher/gradebooks/9223372036854775808").status_code == 403


def test_concurrent_draft_writes_only_one_succeeds(ctx):
    b, _ = state(ctx)
    path = f"/teacher/gradebooks/{b.id}?assessment={ctx.exams[0]}"
    token = csrf(ctx.client, path)
    cookie = ctx.client.get_cookie("session").value
    data = {
        "csrf_token": token,
        "intent": "save",
        "expected_version": b.version,
        "marks-0-enrollment_id": ctx.ids.placement,
        "marks-0-status": "recorded",
        "marks-0-score": "18",
    }

    def send(_):
        c = ctx.env.app.test_client()
        c.set_cookie("session", cookie)
        return c.post(path, data=data).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, range(2))) == [303, 409]
    assert len(state(ctx)[1]) == 1


def test_audit_failure_rolls_back_scores_and_amendment(ctx, monkeypatch):
    path = f"/teacher/gradebooks/{ctx.books[0]}"
    token = csrf(ctx.client, path)

    original_audit = service.log_audit

    def fail(*args, **kwargs):
        # Read authorization succeeds; fail only after domain writes are flushed.
        if args[1] != "READ":
            raise RuntimeError("Synthetic grading audit failure")
        return original_audit(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(service, "log_audit", fail)
        with pytest.raises(RuntimeError, match="Synthetic grading audit"):
            ctx.client.post(
                path,
                data={
                    "csrf_token": token,
                    "intent": "save",
                    "expected_version": state(ctx)[0].version,
                    "marks-0-enrollment_id": ctx.ids.placement,
                    "marks-0-status": "recorded",
                    "marks-0-score": "18",
                },
            )
    assert state(ctx)[1] == []
    b, scores = submitted(ctx)
    path = amendment(ctx, scores[0].id).location
    token = prove(ctx.proof, path)
    with monkeypatch.context() as patch:
        patch.setattr(service, "log_audit", fail)
        with pytest.raises(RuntimeError, match="Synthetic grading audit"):
            ctx.admin_client.post(path, data={"csrf_token": token, "confirmed": "y"})
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.scalar(select(CorrectionRequest)).status == "pending"
        assert store.get(Gradebook, b.id).version == b.version
        assert store.get(StudentScore, scores[0].id).score == 18


def test_concurrent_amendment_confirmation_and_typed_boundary(ctx):
    _, scores = submitted(ctx)
    path = amendment(ctx, scores[0].id).location
    correction_id = int(path.split("/")[-2])
    assert (
        ctx.admin_client.get(
            f"{ADMIN}/attendance/corrections/{correction_id}/confirm"
        ).status_code
        == 403
    )
    token = prove(ctx.proof, path)
    cookie = ctx.admin_client.get_cookie("session").value

    def send(_):
        client = ctx.env.app.test_client()
        client.set_cookie("session", cookie)
        return client.post(
            path, data={"csrf_token": token, "confirmed": "y"}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(send, range(2))) == [303, 303]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.scalar(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.action == "GRADE_OVERRIDE")
            )
            == 1
        )


def test_stale_proposal_and_chained_amendment(ctx):
    _, scores = submitted(ctx)
    first = amendment(ctx, scores[0].id).location
    second = amendment(ctx, scores[0].id, "20").location
    token = prove(ctx.proof, first)
    assert (
        ctx.admin_client.post(
            first, data={"csrf_token": token, "confirmed": "y"}
        ).status_code
        == 303
    )
    token = prove(ctx.proof, second)
    assert (
        ctx.admin_client.post(
            second, data={"csrf_token": token, "confirmed": "y"}
        ).status_code
        == 409
    )
    third = amendment(ctx, scores[0].id, "20").location
    token = prove(ctx.proof, third)
    assert (
        ctx.admin_client.post(
            third, data={"csrf_token": token, "confirmed": "y"}
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        applied = store.scalars(
            select(CorrectionRequest)
            .where(CorrectionRequest.status == "applied")
            .order_by(CorrectionRequest.id)
        ).all()
        assert len(applied) == 2 and applied[1].previous_correction_id == applied[0].id
        assert store.get(StudentScore, scores[0].id).score == 18


def test_override_rejects_expiry_missing_reason_and_unrelated_creator(ctx):
    _, scores = submitted(ctx)
    assert amendment(ctx, scores[0].id, reason="").status_code == 422
    path = amendment(ctx, scores[0].id).location
    _, foreign, _ = enrolled(ctx.env, "academic_admin")
    assert foreign.get(path).status_code == 403
    ctx.env.now[0] += timedelta(minutes=16)
    assert ctx.admin_client.get(path, headers=HTML).location == "/step-up"
    ctx.env.now[0] += timedelta(seconds=31)
    assert (
        post(
            ctx.admin_client,
            "/step-up",
            {
                "password": ctx.admin.password,
                "code": pyotp.TOTP(ctx.secret).at(ctx.env.now[0]),
            },
        ).status_code
        == 303
    )
    assert ctx.admin_client.get(path).status_code == 409


def test_postgres_amendment_immutable_and_populated_downgrade_refuses(ctx, monkeypatch):
    _b, scores = submitted(ctx)
    path = amendment(ctx, scores[0].id).location
    token = prove(ctx.proof, path)
    assert (
        ctx.admin_client.post(
            path, data={"csrf_token": token, "confirmed": "y"}
        ).status_code
        == 303
    )
    for statement in (
        "UPDATE student_scores SET score=10",
        "UPDATE correction_requests SET reason='Changed immutable reason'",
        "DELETE FROM correction_requests",
    ):
        with (
            ctx.env.app.app_context(),
            Session(db.engine) as store,
            pytest.raises(DBAPIError),
        ):
            store.execute(text(statement))
            store.commit()
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
    db.session.remove()
    with (
        ctx.env.app.app_context(),
        pytest.raises(Exception, match="Downgrade refuses score amendment"),
    ):
        downgrade(revision="0008")


def test_frozen_policy_pinned_and_published_term_denied(ctx):
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.get(Term, ctx.ids.term).grading_policy_id = ctx.ids.policy
        store.commit()
    _b, scores = submitted(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Term, ctx.ids.term).status = "locked"
    assert entry(ctx).status_code in (403, 409)
    assert (
        ctx.admin_client.get(f"{ADMIN}/scores/{scores[0].id}/correction").status_code
        == 409
    )
    assert (
        ctx.admin_client.get(
            f"{ADMIN}/classes/{ctx.ids.section}/results/preview"
        ).status_code
        == 409
    )


def test_zero_and_unresolved_absence_do_not_become_passes(ctx):
    assert entry(ctx, 0, "0").status_code == 303
    assert entry(ctx, 1, "", status="absent").status_code == 303
    b, _ = state(ctx)
    assert (
        post(
            ctx.client,
            f"/teacher/gradebooks/{b.id}",
            {"intent": "submit", "expected_version": b.version, "confirmed": "y"},
        ).status_code
        == 303
    )
    b, _ = state(ctx)
    assert (
        post(
            ctx.admin_client,
            f"{ADMIN}/gradebooks/{b.id}",
            {
                "expected_version": b.version,
                "operation": "approve",
                "reason": "Review cannot convert absence to zero.",
            },
        ).status_code
        == 409
    )
    response = ctx.admin_client.get(
        f"{ADMIN}/classes/{ctx.ids.section}/results/preview"
    )
    assert "Incomplete" in response.text and "unresolved" in response.text


def test_transfer_uses_common_assessments_and_preserves_prior_score(ctx):
    assert entry(ctx, 0, "18").status_code == 303
    cut = ctx.day - timedelta(days=1)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        old = store.get(Enrollment, ctx.ids.placement)
        old.end_exclusive = cut
        old.status = "transferred"
        store.flush()
        new = Enrollment(
            student_id=ctx.ids.student,
            class_section_id=ctx.ids.other_section,
            start_date=cut,
            end_exclusive=ctx.end,
            created_by=ctx.admin.id,
            reason="Synthetic dated transfer",
        )
        store.add(new)
        store.flush()
        new_id = new.id
    # The old class retains only the first assessment; destination owns only the second.
    b, _ = state(ctx)
    assert (
        post(
            ctx.client,
            f"/teacher/gradebooks/{b.id}",
            {"intent": "submit", "expected_version": b.version, "confirmed": "y"},
        ).status_code
        == 303
    )
    b, _ = state(ctx)
    assert (
        post(
            ctx.admin_client,
            f"{ADMIN}/gradebooks/{b.id}",
            {
                "expected_version": b.version,
                "operation": "approve",
                "reason": "Reviewed pre-transfer score provenance.",
            },
        ).status_code
        == 303
    )
    foreign_book = ctx.books[1]
    b, _ = state(ctx, foreign_book)
    response = post(
        ctx.other_client,
        f"/teacher/gradebooks/{foreign_book}?assessment={ctx.exams[1]}",
        {
            "intent": "save",
            "expected_version": b.version,
            "marks-0-enrollment_id": ctx.ids.foreign_placement,
            "marks-0-status": "recorded",
            "marks-0-score": "50",
            "marks-1-enrollment_id": new_id,
            "marks-1-status": "recorded",
            "marks-1-score": "64",
        },
    )
    assert response.status_code == 303, response.text
    with ctx.env.app.app_context(), Session(db.engine) as store:
        rows = store.scalars(
            select(StudentScore).where(StudentScore.student_id == ctx.ids.student)
        ).all()
        assert len(rows) == 2 and {r.enrollment_id for r in rows} == {
            ctx.ids.placement,
            new_id,
        }
        assert len({r.assessment_id for r in rows}) == 2
    response = ctx.admin_client.get(
        f"{ADMIN}/classes/{ctx.ids.section}/results/preview"
    )
    assert "No students enrolled" in response.text


def test_archived_profile_dated_eligibility_and_escaping(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        student = store.get(StudentProfile, ctx.ids.student)
        student.is_active = False
        student.full_name_en = "<script>synthetic()</script>"
    assert entry(ctx).status_code == 303
    response = ctx.client.get(f"/teacher/gradebooks/{ctx.books[0]}")
    assert (
        "&lt;script&gt;" in response.text and "<script>synthetic" not in response.text
    )


def test_class_competition_ranking_is_complete_and_curriculum_scoped(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        enrollments = [ctx.ids.placement]
        for i in range(3):
            student = StudentProfile(
                student_code=f"GR-S{i}",
                full_name_kh=f"សិស្សសាកល្បង {i}",
                full_name_en=f"Synthetic ranking student {i}",
            )
            store.add(student)
            store.flush()
            e = Enrollment(
                student_id=student.id,
                class_section_id=ctx.ids.section,
                start_date=ctx.first,
                end_exclusive=ctx.end,
                created_by=ctx.admin.id,
                reason="Synthetic ranking cohort",
            )
            store.add(e)
            store.flush()
            enrollments.append(e.id)
    for book, client, exam_indexes in (
        (ctx.books[0], ctx.client, [0, 1]),
        (ctx.books[2], ctx.other_client, [2]),
    ):
        for index in exam_indexes:
            b, _ = state(ctx, book)
            data = {"intent": "save", "expected_version": b.version}
            maximum = (20, 80, 100)[index]
            for i, (enrollment, percent) in enumerate(
                zip(enrollments, [90, 80, 80, 70], strict=True)
            ):
                data.update(
                    {
                        f"marks-{i}-enrollment_id": enrollment,
                        f"marks-{i}-status": "recorded",
                        f"marks-{i}-score": str(Decimal(percent) * maximum / 100),
                    }
                )
            assert (
                post(
                    client,
                    f"/teacher/gradebooks/{book}?assessment={ctx.exams[index]}",
                    data,
                ).status_code
                == 303
            )
        b, _ = state(ctx, book)
        assert (
            post(
                client,
                f"/teacher/gradebooks/{book}",
                {"intent": "submit", "expected_version": b.version, "confirmed": "y"},
            ).status_code
            == 303
        )
        b, _ = state(ctx, book)
        assert (
            post(
                ctx.admin_client,
                f"{ADMIN}/gradebooks/{book}",
                {
                    "expected_version": b.version,
                    "operation": "approve",
                    "reason": "Synthetic cohort calculation review.",
                },
            ).status_code
            == 303
        )
    page = ctx.admin_client.get(
        f"{ADMIN}/classes/{ctx.ids.section}/results/preview"
    ).text
    rows = re.findall(r"<tr>(.*?)</tr>", page.split("<tbody>", 1)[1], re.DOTALL)
    assert sorted(
        re.findall(r"<td>(.*?)</td>", row, re.DOTALL)[4].strip() for row in rows
    ) == ["1", "2", "2", "4"]
    assert "ATT-S2" not in page and "Incomplete students: 0" in page


@pytest.mark.parametrize(
    "weights", [["50", "49.9999"], ["50", "50.0001"], ["0", "100"]]
)
def test_short_course_requires_complete_positive_weights(weights):
    with pytest.raises(ValueError):
        service.calculate_short_course(
            [AssessmentMark("50", "100", w) for w in weights], "50"
        )


def test_result_preview_bound(ctx, monkeypatch):
    monkeypatch.setattr(service, "MAX_RESULT_CELLS", 1)
    response = ctx.admin_client.get(
        f"{ADMIN}/classes/{ctx.ids.section}/results/preview"
    )
    assert response.status_code == 409
