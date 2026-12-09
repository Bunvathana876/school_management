-- Run against the SMS database after each reviewed migration, before runtime
-- traffic resumes: psql -X -v ON_ERROR_STOP=1 -f scripts/apply_runtime_grants.sql
-- Caller is sms_owner or the authorized provisioning administrator.
-- This reconciles the requested CRUD grant with ARCHITECTURE.md: no runtime
-- deletion of users/history, audit append-only, unknown tables default-denied.
\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(hashtextextended('sms:runtime-grants', 0));
DO $guard$
BEGIN
    IF current_database() !~ '^sms(_[a-z0-9_]+)?$'
       OR (SELECT datdba FROM pg_database WHERE datname = current_database()) <> 'sms_owner'::regrole THEN
        RAISE EXCEPTION 'Refusing grants outside an sms_owner-owned SMS database';
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'sms_app_user'
        AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls OR rolinherit)
    ) OR EXISTS (
        SELECT 1 FROM pg_auth_members
        WHERE member = 'sms_app_user'::regrole OR roleid = 'sms_owner'::regrole
    ) OR EXISTS (
        SELECT 1 FROM pg_shdepend WHERE refclassid = 'pg_authid'::regclass
        AND refobjid = 'sms_app_user'::regrole AND deptype = 'o'
    ) THEN
        RAISE EXCEPTION 'Unsafe runtime role attributes, memberships or ownership';
    END IF;
END
$guard$;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, sms_app_user;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, sms_app_user;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC, sms_app_user;

DO $grants$
DECLARE
    table_name text;
    table_oid regclass;
    sequence_row record;
    approved_tables text[] := ARRAY[
        'users', 'auth_sessions', 'auth_throttles', 'activation_tokens', 'admin_actions', 'import_jobs', 'student_profiles',
        'teacher_profiles', 'guardian_profiles', 'guardian_links', 'school_settings',
        'academic_years', 'terms', 'grade_levels', 'curricula', 'subjects',
        'curriculum_subjects', 'classrooms', 'class_sections', 'enrollments',
        'progressions', 'teaching_assignments', 'timetable_slots', 'calendar_events',
        'attendance_sessions', 'attendance_records', 'grading_policies',
        'policy_subjects', 'assessments', 'gradebooks', 'student_scores',
        'result_publications', 'term_results', 'term_result_subjects',
        'correction_requests', 'audit_logs', 'course_programs'
    ];
BEGIN
    FOREACH table_name IN ARRAY approved_tables LOOP
        table_oid := to_regclass(format('public.%I', table_name));
        IF table_oid IS NULL THEN CONTINUE; END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_class WHERE oid = table_oid
                       AND relowner = 'sms_owner'::regrole AND relkind IN ('r', 'p')) THEN
            RAISE EXCEPTION 'Approved table must be a table owned by sms_owner';
        END IF;
        -- The requested CRUD baseline and protective revocations share one
        -- transaction; no other connection observes an overprivileged window.
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE %s TO sms_app_user', table_oid);
        EXECUTE format('REVOKE DELETE, TRUNCATE ON TABLE %s FROM sms_app_user', table_oid);
        IF table_name IN ('term_results', 'term_result_subjects', 'audit_logs') THEN
            EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON TABLE %s FROM sms_app_user', table_oid);
        END IF;
        FOR sequence_row IN
            SELECT DISTINCT seq.oid::regclass AS sequence_name
            FROM pg_class seq JOIN pg_depend dep ON dep.objid = seq.oid
            WHERE seq.relkind = 'S' AND seq.relowner = 'sms_owner'::regrole
              AND dep.classid = 'pg_class'::regclass
              AND dep.refclassid = 'pg_class'::regclass
              AND dep.refobjid = table_oid AND dep.deptype IN ('a', 'i')
        LOOP
            EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO sms_app_user', sequence_row.sequence_name);
        END LOOP;
    END LOOP;
    -- Explicit post-migration audit command, guarded for the empty Stage 1 DB.
    IF to_regclass('public.audit_logs') IS NOT NULL THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON TABLE public.audit_logs FROM sms_app_user;
    END IF;
END
$grants$;
COMMIT;
