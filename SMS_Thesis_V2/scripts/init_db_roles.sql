-- Run with psql -X -v ON_ERROR_STOP=1 -v sms_database=sms -f this_file.sql
-- Connect as a cluster provisioning administrator to a maintenance database.
-- No passwords are generated, embedded or changed. Use psql \password through
-- the operator's protected connection after provisioning; never pass a password
-- via -v, SQL command text, source control or shell arguments.
\set ON_ERROR_STOP on
\if :{?sms_database}
\else
  \set sms_database sms
\endif

SELECT :'sms_database' ~ '^sms(_[a-z0-9_]+)?$' AS valid_database_name \gset
\if :valid_database_name
\else
  DO $$ BEGIN RAISE EXCEPTION 'Database name must be sms or sms_ followed by lowercase letters/digits/underscores'; END $$;
\endif

BEGIN;
SELECT pg_advisory_xact_lock(hashtextextended('sms:role-bootstrap', 0));
DO $bootstrap$
DECLARE
    role_name text;
    role_row record;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['sms_owner', 'sms_app_user'] LOOP
        SELECT * INTO role_row FROM pg_roles WHERE rolname = role_name;
        IF FOUND THEN
            IF role_row.rolsuper OR role_row.rolcreatedb OR role_row.rolcreaterole
               OR role_row.rolreplication OR role_row.rolbypassrls OR role_row.rolinherit THEN
                RAISE EXCEPTION 'Existing SMS role has unexpected elevated attributes; operator review required';
            END IF;
        ELSE
            EXECUTE format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS', role_name);
        END IF;
    END LOOP;
    IF EXISTS (
        SELECT 1 FROM pg_auth_members
        WHERE member IN (SELECT oid FROM pg_roles WHERE rolname IN ('sms_owner', 'sms_app_user'))
           OR roleid IN (SELECT oid FROM pg_roles WHERE rolname IN ('sms_owner', 'sms_app_user'))
    ) THEN
        RAISE EXCEPTION 'SMS role memberships require operator review; role inheritance/SET ROLE is not allowed';
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_shdepend
        WHERE refclassid = 'pg_authid'::regclass
          AND refobjid = 'sms_app_user'::regrole AND deptype = 'o'
    ) THEN
        RAISE EXCEPTION 'Runtime role must not own database objects';
    END IF;
END
$bootstrap$;
COMMIT;

-- CREATE DATABASE cannot run in a transaction. Quote the validated identifier;
-- never interpolate a password or untrusted identifier into SQL.
SELECT format('CREATE DATABASE %I OWNER sms_owner ENCODING ''UTF8'' TEMPLATE template0', :'sms_database')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'sms_database')
\gexec

SELECT datdba = 'sms_owner'::regrole AS expected_owner
FROM pg_database WHERE datname = :'sms_database' \gset
\if :expected_owner
\else
  DO $$ BEGIN RAISE EXCEPTION 'Existing database is not owned by sms_owner; refusing to take ownership'; END $$;
\endif

\connect :sms_database
BEGIN;
REVOKE ALL ON DATABASE :"sms_database" FROM PUBLIC, sms_app_user;
GRANT CONNECT ON DATABASE :"sms_database" TO sms_app_user;
ALTER SCHEMA public OWNER TO sms_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC, sms_app_user;
GRANT USAGE ON SCHEMA public TO sms_app_user;

-- New tables stay inaccessible until reviewed post-migration grants are applied.
-- Remove BOTH global and schema-specific defaults from any previous bootstrap.
ALTER DEFAULT PRIVILEGES FOR ROLE sms_owner REVOKE ALL ON TABLES FROM PUBLIC, sms_app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE sms_owner IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC, sms_app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE sms_owner REVOKE ALL ON SEQUENCES FROM PUBLIC, sms_app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE sms_owner IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC, sms_app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE sms_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC, sms_app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE sms_owner IN SCHEMA public REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC, sms_app_user;
COMMIT;

-- Reusable, transactionally safe grants for already migrated tables. Empty
-- Stage 1 databases are supported; no application table is created here.
\ir apply_runtime_grants.sql
