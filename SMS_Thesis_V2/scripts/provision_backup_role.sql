-- Run against the initialized SMS database as the provisioning administrator.
-- Set a new backup login password separately via \password.
\set ON_ERROR_STOP on
BEGIN;
DO $guard$
BEGIN
    IF current_database() !~ '^sms(_[a-z0-9_]+)?$'
       OR (SELECT datdba FROM pg_database WHERE datname = current_database()) <> 'sms_owner'::regrole THEN
        RAISE EXCEPTION 'Refusing backup grants outside an sms_owner-owned SMS database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sms_backup') THEN
        CREATE ROLE sms_backup LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sms_backup'
        AND (NOT rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolinherit OR rolreplication OR rolbypassrls))
       OR EXISTS (SELECT 1 FROM pg_auth_members
           WHERE member = 'sms_backup'::regrole OR roleid = 'sms_backup'::regrole)
       OR EXISTS (SELECT 1 FROM pg_shdepend
           WHERE refclassid = 'pg_authid'::regclass AND refobjid = 'sms_backup'::regrole AND deptype = 'o') THEN
        RAISE EXCEPTION 'Backup login has unexpected attributes, memberships or ownership';
    END IF;
END
$guard$;
REVOKE ALL ON DATABASE :"DBNAME" FROM sms_backup;
GRANT CONNECT ON DATABASE :"DBNAME" TO sms_backup;
REVOKE ALL ON SCHEMA public FROM sms_backup;
GRANT USAGE ON SCHEMA public TO sms_backup;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM sms_backup;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM sms_backup;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM sms_backup;
-- This complete backup covers the current app schema. Reapply after migrations;
-- no default/future grants and no blanket cluster-wide reader role.
GRANT SELECT ON ALL TABLES IN SCHEMA public TO sms_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO sms_backup;
COMMIT;
