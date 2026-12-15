# Graph Report - school_management  (2026-12-15)

## Corpus Check
- 178 files · ~218,305 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 61 file(s) not represented in the graph (top: (none) 22, .css 18, .example 5)

## Summary
- 2145 nodes · 6694 edges · 105 communities (86 shown, 19 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 214 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `11cab896`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- test_csv_import.py
- role_required
- admin_academic/scheduling.py
- admin_academic/imports.py
- log_audit
- test_authentication.py
- teacher.py
- test_attendance_workflow.py
- extensions.py
- verified_current_user
- create_app
- post
- test_admin_super.py
- test_api.py
- identity_service.py
- security/sessions.py
- import_service.py
- seed_records
- sqlalchemy
- test_schedule_conflicts.py
- pytest
- package.json
- test_no_redirect_loop_when_auth_handlers_absent
- test_academic_integrity.py
- test_rules.py
- PageHeader
- test_reports_localization.py
- forms/academic.py
- test_migrations.py
- ui.tsx
- grading_service/__init__.py
- conftest.py
- locale.ts
- Decimal
- role_required
- frontend
- compilerOptions
- blueprints/admin_super.py
- portal.py
- backup
- web
- config.py
- local_db.py
- academic_service.py
- getTranslator
- test_postgresql_privileges.py
- migrate
- edit
- nginx
- nginx
- production.py
- create_frontend_app
- re
- next
- cli.py
- overview/page.tsx
- pathlib
- publication_service.py
- migrate
- secrets
- web
- types.ts
- api.ts
- app/__init__.py
- db
- cookie
- AssessmentMark
- security_app
- backup
- options
- environment
- secrets
- edge_net
- docker-compose.yml
- volumes
- environment
- healthcheck
- db
- backup_db.sh
- options
- test_backend.sh
- test_production_deployment.py
- integrity.sh
- postcss.config.mjs
- 15-sms-host-check.sh
- environment
- decorators.py
- ExactNumeric
- edge_net
- services
- volumes
- healthcheck
- publish_term
- test_public_metadata_never_bypasses_csrf

## God Nodes (most connected - your core abstractions)
1. `role_required()` - 105 edges
2. `post()` - 93 edges
3. `get()` - 74 edges
4. `sign_in()` - 61 edges
5. `object_required()` - 57 edges
6. `log_audit()` - 52 edges
7. `getTranslator()` - 48 edges
8. `csrf()` - 47 edges
9. `create_app()` - 46 edges
10. `StudentProfile` - 46 edges

## Surprising Connections (you probably didn't know these)
- `seed_records()` --calls--> `SchoolSetting`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/academic.py
- `build_term()` --calls--> `StudentScore`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/operations.py
- `ensure_account()` --calls--> `User`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/user.py
- `build_term()` --indirect_call--> `today()`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/services/academic_service.py
- `portal_overview()` --calls--> `log_audit()`  [INFERRED]
  frontend/integration/api.py → SMS_Thesis_V2/app/services/audit_service.py

## Import Cycles
- None detected.

## Communities (105 total, 19 thin omitted)

### Community 0 - "test_csv_import.py"
Cohesion: 0.10
Nodes (41): job_scope(), commit(), concurrent_commits(), csv_bytes(), ctx(), parent_csv(), person(), test_account_auth_version_change_invalidates_preview() (+33 more)

### Community 1 - "role_required"
Cohesion: 0.05
Nodes (65): academic_attendance(), academic_gradebooks(), academic_metrics(), academic_parent_links(), academic_publications(), academic_reports(), academic_resource(), csrf_token() (+57 more)

### Community 2 - "admin_academic/scheduling.py"
Cohesion: 0.10
Nodes (25): import_last_date(), import_local_time(), last_included_date(), page_number(), report_decimal(), assignments(), attendance_correction(), attendance_detail() (+17 more)

### Community 3 - "admin_academic/imports.py"
Cohesion: 0.16
Nodes (9): import_preview(), import_summary(), import_template(), import_upload(), review_imported_link(), ImportCommitForm, ImportedLinkReviewForm, ImportForm (+1 more)

### Community 4 - "log_audit"
Cohesion: 0.11
Nodes (21): AuditLog, StudentProfile, list_links(), list_resource(), correlation_id(), log_audit(), record_security_event(), _safe_json() (+13 more)

### Community 5 - "test_authentication.py"
Cohesion: 0.12
Nodes (42): make_synthetic_account(), academic_env(), test_curriculum_new_version_and_offering_preserve_referenced_version(), test_every_academic_route_denies_other_roles(), test_minimal_profile_registration_compatible_account_and_no_pii_audit(), test_reference_setup_and_pending_mfa_denial(), test_setup_flow_current_year_course_calendar_and_bilingual_class(), ctx() (+34 more)

### Community 6 - "teacher.py"
Cohesion: 0.08
Nodes (21): attendance_sheet(), attendance_summary(), gradebook(), gradebooks(), AttendanceCorrectionForm, AttendanceForm, ConfirmAttendanceCorrectionForm, MarkForm (+13 more)

### Community 7 - "test_attendance_workflow.py"
Cohesion: 0.12
Nodes (40): current(), held(), marks(), open_sheet(), path(), policy_variant(), prepare(), prove() (+32 more)

### Community 8 - "extensions.py"
Cohesion: 0.10
Nodes (25): AcademicYear, Classroom, Curriculum, CurriculumSubject, GradeLevel, Subject, choices(), date_interval() (+17 more)

### Community 9 - "verified_current_user"
Cohesion: 0.29
Nodes (3): load_user(), load_verified_request(), verified_current_user()

### Community 10 - "create_app"
Cohesion: 0.11
Nodes (22): create_app(), test_public_marker_cannot_expose_mfa(), test_private_key_file_permissions_and_invalid_keys(), test_production_requires_external_mfa_key(), configured(), test_client_session_claims_never_enable_protected_routes(), test_configuration_classes(), test_extensions_initialize_without_database_connection() (+14 more)

### Community 11 - "post"
Cohesion: 0.10
Nodes (33): prepare_guardian(), prove(), test_domain_audit_failure_rolls_back_academic_operations(), test_guardian_authority_revokes_live_parent_access(), test_guardian_grant_revoke_requires_exact_fresh_confirmation(), test_guardian_stale_version_cross_operation_and_expired_proof(), amendment(), configure_draft() (+25 more)

### Community 12 - "test_admin_super.py"
Cohesion: 0.11
Nodes (33): admin_env(), create(), execute(), prepare(), prove(), test_account_write_and_proposal_execution_roll_back_if_audit_fails(), test_audit_filter_redaction_escape_and_local_date_boundaries(), test_concurrent_allocations_are_unique_and_preserve_previous_codes() (+25 more)

### Community 13 - "test_api.py"
Cohesion: 0.07
Nodes (17): accounts(), app(), clients(), csrf(), fresh_code(), sign_in(), test_anonymous_requests_are_denied(), test_csrf_token_works_only_for_its_own_session() (+9 more)

### Community 14 - "identity_service.py"
Cohesion: 0.08
Nodes (50): change_password(), complete(), dashboard(), login(), logout(), mfa_setup(), mfa_verify(), stale_authentication() (+42 more)

### Community 15 - "security/sessions.py"
Cohesion: 0.14
Nodes (18): audit_denial(), auth_destination(), register_session_guard(), enforce_session(), authorized_transaction(), lock_security_writes(), required_phase(), touch_activity() (+10 more)

### Community 16 - "import_service.py"
Cohesion: 0.12
Nodes (20): ImportJob, canonical(), _cell_errors(), commit_import(), create_preview(), digest(), _duplicates(), email_key() (+12 more)

### Community 17 - "seed_records"
Cohesion: 0.53
Nodes (5): seed_records(), ensure_account(), ensure_policy(), get_or_create(), one()

### Community 18 - "sqlalchemy"
Cohesion: 0.10
Nodes (8): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade()

### Community 19 - "test_schedule_conflicts.py"
Cohesion: 0.11
Nodes (27): week_start(), concurrent_posts(), created_slot(), edit_values(), submit(), test_adjacency_other_day_disjoint_dates(), test_advisory_check_ajax_uses_csrf_and_saves_nothing(), test_concurrent_conflicting_creates_only_one_succeeds() (+19 more)

### Community 20 - "pytest"
Cohesion: 0.13
Nodes (24): SchoolSetting, append_audit(), seed_initial(), ensure(), test_exact_numeric_accepts_exact_values(), test_exact_numeric_rejects_unsafe_input(), test_only_one_current_year_even_without_date_overlap(), test_profiles_independent_and_role_compatible() (+16 more)

### Community 21 - "package.json"
Cohesion: 0.06
Nodes (39): RFC-6238, base32Decode(), DemoAccount, generateTotp(), loadDemoAccounts(), signIn(), config, react-dom@19.3.1 (+31 more)

### Community 23 - "test_academic_integrity.py"
Cohesion: 0.07
Nodes (23): Enrollment, StudentScore, test_attendance_recurrence_and_utc_end(), test_concurrent_last_seat_only_one_insert(), worker(), test_concurrent_slot_collision_only_one_insert(), worker(), test_last_super_admin_concurrent_changes() (+15 more)

### Community 24 - "test_rules.py"
Cohesion: 0.12
Nodes (20): attendance_summary(), AttendanceSummary, intervals_overlap(), shared_weekday(), Slot, slot_conflicts(), test_attendance_count_and_rate(), test_attendance_reject_unfinalized() (+12 more)

### Community 25 - "PageHeader"
Cohesion: 0.23
Nodes (22): AttendancePage(), ParentLinksPage(), PublicationsPage(), HEADERS, KHMER, LABELS, NUMERIC, RESOURCE_TITLES (+14 more)

### Community 26 - "test_reports_localization.py"
Cohesion: 0.08
Nodes (33): GuardianLink, _execute_worker(), render_pdf(), render(), ctx(), test_active_term_and_switcher(), test_all_family_routes(), test_pdf_requires_parent_selected_child() (+25 more)

### Community 27 - "forms/academic.py"
Cohesion: 0.11
Nodes (29): fill_choices(), assignment_new(), add_offering(), confirm_link(), create_link(), directory(), editor(), enroll() (+21 more)

### Community 28 - "test_migrations.py"
Cohesion: 0.08
Nodes (13): AdminAction, AuthThrottle, test_migration_missing_owner_and_wrong_database(), test_migration_requires_separate_owner_identity(), test_populated_downgrade_preserves_history(), test_populated_session_downgrade_refused(), test_stage3_upgrade_preserves_stage2_data(), test_stage3b_downgrade_refuses_attempt_history() (+5 more)

### Community 29 - "ui.tsx"
Cohesion: 0.15
Nodes (20): AcademicDashboard(), CATALOGS, generateMetadata(), Row(), Task(), SuperDashboard(), WorkspaceError(), generateMetadata() (+12 more)

### Community 30 - "grading_service/__init__.py"
Cohesion: 0.05
Nodes (130): can_teacher_manage_slot(), now_utc(), active(), add_offering(), audit(), class_scope(), confirm_link(), curriculum_scope() (+122 more)

### Community 31 - "conftest.py"
Cohesion: 0.10
Nodes (10): academic_fixture(), clean_application_environment(), mfa_key_file(), migrated_fixture(), model_db(), postgres_cluster(), PrivatePostgres, stage2_database() (+2 more)

### Community 32 - "locale.ts"
Cohesion: 0.17
Nodes (17): generateMetadata(), RootLayout(), viewport, AppShell(), ICONS, NavLinks(), SignOut(), KHMER (+9 more)

### Community 33 - "Decimal"
Cohesion: 0.23
Nodes (9): competition_ranks(), decimal_value(), letter_grade(), _percentage(), round_average(), term_average(), test_competition_rank_ties_use_published_precision(), test_normalized_subject_and_coefficients() (+1 more)

### Community 34 - "role_required"
Cohesion: 0.14
Nodes (26): failure(), assessment_form(), confirm_grade_correction(), confirm_publication(), download_class_reports(), download_report(), edit_assessment(), edit_policy() (+18 more)

### Community 35 - "frontend"
Cohesion: 0.11
Nodes (18): web, HOSTNAME, NODE_ENV, PORT, SMS_BACKEND_URL, cap_drop, depends_on, environment (+10 more)

### Community 36 - "compilerOptions"
Cohesion: 0.09
Nodes (21): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+13 more)

### Community 37 - "blueprints/admin_super.py"
Cohesion: 0.16
Nodes (22): grading_home(), publications(), reports(), dashboard(), audit_logs(), confirm_action(), create_user(), dashboard() (+14 more)

### Community 38 - "portal.py"
Cohesion: 0.06
Nodes (52): attendance_context(), attendance_page(), download_report(), family_page(), latest_exam(), overview(), parent_dashboard(), published_context() (+44 more)

### Community 39 - "backup"
Cohesion: 0.12
Nodes (17): cap_drop, entrypoint, environment, image, networks, profiles, read_only, secrets (+9 more)

### Community 40 - "web"
Cohesion: 0.13
Nodes (16): context, dockerfile, build, web, build, cap_drop, image, mem_limit (+8 more)

### Community 41 - "config.py"
Cohesion: 0.18
Nodes (6): BaseConfig, configure_app(), DevelopmentConfig, load_mfa_keys(), ProductionConfig, TestingConfig

### Community 42 - "local_db.py"
Cohesion: 0.30
Nodes (12): cmd_init(), cmd_seed_demo(), ensure_env_and_keys(), find_pg_bin(), main(), owner_url(), pg_is_running(), run_sql_script() (+4 more)

### Community 43 - "academic_service.py"
Cohesion: 0.13
Nodes (17): build_term(), Term, ClassSection, TeachingAssignment, PolicySubject, Assessment, AttendanceRecord, AttendanceSession (+9 more)

### Community 44 - "getTranslator"
Cohesion: 0.20
Nodes (14): generateMetadata(), generateMetadata(), generateMetadata(), generateMetadata(), ReportsPage(), generateMetadata(), generateMetadata(), PortalReportsPage() (+6 more)

### Community 45 - "test_postgresql_privileges.py"
Cohesion: 0.23
Nodes (9): query(), test_audit_jsonb_append_and_snapshot_insert(), test_bootstrap_and_postmigration_are_idempotent(), test_failed_grant_review_rolls_back_privilege_changes(), test_grants_remove_accidental_public_and_runtime_audit_rights(), test_new_table_is_denied_before_and_after_grant_review(), test_runtime_connect_read_insert_update_and_sequence_privileges(), test_simultaneous_grant_passes_leave_audit_restricted() (+1 more)

### Community 46 - "migrate"
Cohesion: 0.13
Nodes (15): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+7 more)

### Community 47 - "edit"
Cohesion: 0.50
Nodes (5): edit(), test_homeroom_requires_active_teacher_profile_and_compatible_account(), test_referenced_and_locked_setup_changes_rejected(), test_soft_archive_restore_stale_and_invalid_inputs(), values()

### Community 48 - "nginx"
Cohesion: 0.13
Nodes (15): frontend, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, condition, cap_add, cap_drop, depends_on, environment (+7 more)

### Community 49 - "nginx"
Cohesion: 0.13
Nodes (15): web, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, cap_add, cap_drop, depends_on, environment, image (+7 more)

### Community 50 - "production.py"
Cohesion: 0.15
Nodes (6): create_production_frontend_app(), __getattr__(), create_production_app(), load_signing_key(), trust_single_edge(), __getattr__()

### Community 51 - "create_frontend_app"
Cohesion: 0.20
Nodes (3): create_frontend_app(), register_api(), __getattr__()

### Community 53 - "next"
Cohesion: 0.14
Nodes (9): config, FLASK_PATHS, dependencies, lucide-react@1.77.0, next@16.4.6, react@19.3.1, lucide-react, next (+1 more)

### Community 54 - "cli.py"
Cohesion: 0.23
Nodes (3): purge_import_previews_command(), register_cli(), seed_initial_command()

### Community 55 - "overview/page.tsx"
Cohesion: 0.23
Nodes (10): DAYS, generateMetadata(), PortalOverviewPage(), Row(), DAYS, generateMetadata(), PortalSchedulePage(), ChildSwitcher() (+2 more)

### Community 56 - "pathlib"
Cohesion: 0.15
Nodes (4): main(), upgrade(), upgrade(), upgrade()

### Community 57 - "publication_service.py"
Cohesion: 0.17
Nodes (13): ResultPublication, TermResult, TermResultSubject, report_contract(), _collect(), digest(), _owned(), plain() (+5 more)

### Community 58 - "migrate"
Cohesion: 0.14
Nodes (14): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+6 more)

### Community 59 - "secrets"
Cohesion: 0.15
Nodes (13): file, file, file, file, file, file, secrets, backup_pgpass (+5 more)

### Community 60 - "web"
Cohesion: 0.15
Nodes (13): web, build, cap_drop, image, mem_limit, networks, pids_limit, read_only (+5 more)

### Community 61 - "types.ts"
Cohesion: 0.21
Nodes (10): generateMetadata(), AttendanceSessionRow, AuditRow, GradebookRow, Lesson, NavItem, Page, ParentLinkRow (+2 more)

### Community 62 - "api.ts"
Cohesion: 0.24
Nodes (8): generateMetadata(), ROLE_LABELS, dynamic, WorkspaceLayout(), ApiError, apiGet(), request(), SuperMetrics

### Community 63 - "app/__init__.py"
Cohesion: 0.20
Nodes (3): register_transport_guard(), test_public_health_only(), test_undeclared_route_denied()

### Community 64 - "db"
Cohesion: 0.17
Nodes (12): environment, image, networks, restart, secrets, security_opt, volumes, POSTGRES_DB (+4 more)

### Community 65 - "cookie"
Cohesion: 0.13
Nodes (14): test_enrollment_dates_capacity_and_concurrent_last_seat(), worker(), worker(), cookie(), send(), stage(), test_concurrent_confirmation_is_idempotent(), execute() (+6 more)

### Community 66 - "AssessmentMark"
Cohesion: 0.22
Nodes (10): calculate_short_course(), AssessmentMark, subject_average(), test_demo_letter_bands_at_thresholds(), test_k12_normalization_and_coefficient_weights(), test_short_course_normalizes_distinct_module_maxima(), test_short_course_weighted_percentage_and_pass_boundary(), test_calculation_examples_and_course_separation() (+2 more)

### Community 68 - "backup"
Cohesion: 0.20
Nodes (10): cap_drop, entrypoint, image, networks, profiles, read_only, secrets, security_opt (+2 more)

### Community 69 - "options"
Cohesion: 0.31
Nodes (10): logging, logging, driver, options, logging, logging, max-file, max-size (+2 more)

### Community 70 - "environment"
Cohesion: 0.24
Nodes (10): DATABASE_URL, PGPASSFILE, SMS_ENV, SMS_MFA_KEY_FILE, SMS_MIGRATION_DATABASE_URL, SMS_PROXY_IP, SMS_SECRET_KEY_FILE, TRUSTED_HOSTS (+2 more)

### Community 71 - "secrets"
Cohesion: 0.15
Nodes (13): file, file, file, file, file, file, secrets, backup_pgpass (+5 more)

### Community 72 - "edge_net"
Cohesion: 0.22
Nodes (9): internal, subnet, ipam, ipv4_address, config, networks, backend_net, edge_net (+1 more)

### Community 73 - "docker-compose.yml"
Cohesion: 0.25
Nodes (7): services, volumes, pgdata, x-logs, driver, x-no-escalation, security_opt

### Community 74 - "volumes"
Cohesion: 0.36
Nodes (8): volumes, create_host_path, volumes, bind, read_only, source, target, type

### Community 75 - "environment"
Cohesion: 0.29
Nodes (7): environment, PGDATABASE, PGHOST, PGPORT, PGUSER, SMS_BACKUP_DIR, SMS_BACKUP_ENCRYPTED_STORAGE

### Community 76 - "healthcheck"
Cohesion: 0.43
Nodes (7): healthcheck, interval, retries, start_period, test, timeout, healthcheck

### Community 77 - "db"
Cohesion: 0.17
Nodes (12): environment, image, networks, restart, secrets, security_opt, volumes, POSTGRES_DB (+4 more)

### Community 78 - "backup_db.sh"
Cohesion: 0.47
Nodes (4): fail(), PGCONNECT_TIMEOUT, private(), backup_db.sh script

### Community 79 - "options"
Cohesion: 0.29
Nodes (11): logging, logging, logging, driver, options, logging, logging, max-file (+3 more)

### Community 80 - "test_backend.sh"
Cohesion: 0.50
Nodes (3): PYTHONDONTWRITEBYTECODE, test_backend.sh script, SMS_TEST_PG_BIN

### Community 81 - "test_production_deployment.py"
Cohesion: 0.25
Nodes (4): test_backup_and_restore_in_private_postgres(), test_compose_resolves_private_db_and_separate_secret_mounts(), test_nginx_host_template_rejects_unsafe_values(), test_production_wsgi_trusts_only_configured_edge()

### Community 96 - "environment"
Cohesion: 0.24
Nodes (10): DATABASE_URL, PGPASSFILE, SMS_ENV, SMS_MFA_KEY_FILE, SMS_MIGRATION_DATABASE_URL, SMS_PROXY_IP, SMS_SECRET_KEY_FILE, TRUSTED_HOSTS (+2 more)

### Community 97 - "decorators.py"
Cohesion: 0.22
Nodes (6): _declare(), public(), decorate(), wrapped(), decorate(), wrapped()

### Community 99 - "edge_net"
Cohesion: 0.22
Nodes (9): internal, subnet, ipam, ipv4_address, config, networks, backend_net, edge_net (+1 more)

### Community 100 - "services"
Cohesion: 0.25
Nodes (7): services, volumes, pgdata, x-logs, driver, x-no-escalation, security_opt

### Community 101 - "volumes"
Cohesion: 0.36
Nodes (8): volumes, create_host_path, volumes, bind, read_only, source, target, type

### Community 102 - "healthcheck"
Cohesion: 0.50
Nodes (8): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck

### Community 103 - "publish_term"
Cohesion: 0.67
Nodes (3): publish_term(), post(), token()

## Knowledge Gaps
- **4 isolated node(s):** `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN`, `RFC-6238`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 597 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `role_required()` connect `blueprints/admin_super.py` to `role_required`, `role_required`, `admin_academic/imports.py`, `admin_academic/scheduling.py`, `decorators.py`, `portal.py`, `teacher.py`, `security_app`, `test_authentication.py`, `identity_service.py`, `create_frontend_app`, `test_no_redirect_loop_when_auth_handlers_absent`, `forms/academic.py`?**
  _High betweenness centrality (0.044) - this node is a cross-community bridge._
- **What connects `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN` to the rest of the system?**
  _4 weakly-connected nodes found - possible missing edges._
- **Should `test_csv_import.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10119047619047619 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `role_required`, `role_required`, `security_app`, `test_authentication.py`, `test_public_metadata_never_bypasses_csrf`, `config.py`, `academic_service.py`, `test_postgresql_privileges.py`, `security/sessions.py`, `production.py`, `cli.py`, `test_no_redirect_loop_when_auth_handlers_absent`, `conftest.py`, `app/__init__.py`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `role_required` be split into smaller, more focused modules?**
  _Cohesion score 0.051590483827853514 - nodes in this community are weakly interconnected._
- **Why does `object_required()` connect `role_required` to `role_required`, `admin_academic/scheduling.py`, `admin_academic/imports.py`, `decorators.py`, `blueprints/admin_super.py`, `portal.py`, `teacher.py`, `security_app`, `test_authentication.py`, `forms/academic.py`?**
  _High betweenness centrality (0.015) - this node is a cross-community bridge._
- **Should `admin_academic/scheduling.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0960960960960961 - nodes in this community are weakly interconnected._