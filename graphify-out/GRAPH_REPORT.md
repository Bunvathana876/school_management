# Graph Report - school_management  (2026-12-16)

## Corpus Check
- 182 files · ~220,078 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 23, .css 18, .example 5)

## Summary
- 2209 nodes · 6790 edges · 103 communities (84 shown, 19 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 215 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `36dd17cd`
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
- user.py
- attendance_service/__init__.py
- create_app
- post
- test_admin_super.py
- test_api.py
- identity_service.py
- security/sessions.py
- schedule_service.py
- steps
- sqlalchemy
- test_schedule_conflicts.py
- pytest
- package.json
- get
- test_admin_academic.py
- test_rules.py
- getTranslator
- test_family_portal.py
- setup.py
- ui_context.py
- test_production_deployment.py
- grading_service/__init__.py
- conftest.py
- admin_academic/common.py
- models/__init__.py
- role_required
- frontend
- compilerOptions
- blueprints/admin_super.py
- test_idor_policies.py
- backup
- web
- config.py
- local_db.py
- verified_current_user
- seed_records
- auth_app
- migrate
- edit
- nginx
- nginx
- production.py
- create_frontend_app
- demo_seed.py
- dev.sh
- cli.py
- test_no_redirect_loop_when_auth_handlers_absent
- test_reports_localization.py
- publication_service.py
- migrate
- secrets
- web
- test_public_marker_cannot_expose_mfa
- app/__init__.py
- db
- cookie
- academic_service.py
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
- integrity.sh
- postcss.config.mjs
- 15-sms-host-check.sh
- environment
- decorate
- blueprints/auth.py
- edge_net
- services
- volumes
- healthcheck
- portal.py
- pdf_service.py

## God Nodes (most connected - your core abstractions)
1. `role_required()` - 106 edges
2. `post()` - 93 edges
3. `get()` - 75 edges
4. `sign_in()` - 61 edges
5. `object_required()` - 58 edges
6. `log_audit()` - 52 edges
7. `getTranslator()` - 48 edges
8. `csrf()` - 47 edges
9. `create_app()` - 46 edges
10. `StudentProfile` - 46 edges

## Surprising Connections (you probably didn't know these)
- `seed_records()` --calls--> `SchoolSetting`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/academic.py
- `build_term()` --calls--> `TeachingAssignment`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/enrollment.py
- `ensure_account()` --calls--> `User`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/user.py
- `build_term()` --indirect_call--> `today()`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/services/academic_service.py
- `portal_overview()` --calls--> `log_audit()`  [INFERRED]
  frontend/integration/api.py → SMS_Thesis_V2/app/services/audit_service.py

## Import Cycles
- None detected.

## Communities (103 total, 19 thin omitted)

### Community 0 - "test_csv_import.py"
Cohesion: 0.10
Nodes (41): commit(), concurrent_commits(), csv_bytes(), ctx(), parent_csv(), person(), test_account_auth_version_change_invalidates_preview(), test_all_row_errors_no_partial_job_or_records() (+33 more)

### Community 1 - "role_required"
Cohesion: 0.11
Nodes (23): academic_attendance(), academic_gradebooks(), academic_parent_links(), academic_publications(), academic_reports(), academic_resource(), csrf_token(), gradebook_rows() (+15 more)

### Community 2 - "admin_academic/scheduling.py"
Cohesion: 0.14
Nodes (25): page_number(), grading_home(), publications(), reports(), assignment_new(), assignments(), attendance_correction(), attendance_detail() (+17 more)

### Community 3 - "admin_academic/imports.py"
Cohesion: 0.17
Nodes (9): import_preview(), import_template(), import_upload(), review_imported_link(), ImportCommitForm, ImportedLinkReviewForm, ImportForm, choice_data() (+1 more)

### Community 4 - "log_audit"
Cohesion: 0.13
Nodes (18): AuditLog, correlation_id(), list_audit_logs(), log_audit(), record_security_event(), request_source(), _safe_json(), _viewer_payload() (+10 more)

### Community 5 - "test_authentication.py"
Cohesion: 0.13
Nodes (42): _decrypt(), make_synthetic_account(), synthetic_account(), academic_env(), test_curriculum_new_version_and_offering_preserve_referenced_version(), test_every_academic_route_denies_other_roles(), test_minimal_profile_registration_compatible_account_and_no_pii_audit(), test_reference_setup_and_pending_mfa_denial() (+34 more)

### Community 6 - "teacher.py"
Cohesion: 0.07
Nodes (24): attendance_sheet(), attendance_summary(), dashboard(), gradebook(), gradebooks(), schedule(), reference(), AttendanceCorrectionForm (+16 more)

### Community 7 - "test_attendance_workflow.py"
Cohesion: 0.13
Nodes (38): current(), held(), marks(), open_sheet(), path(), policy_variant(), prepare(), prove() (+30 more)

### Community 8 - "user.py"
Cohesion: 0.15
Nodes (6): UTCDateTime, ActivationToken, AdminAction, AuthThrottle, User, test_names_filters_pagination_and_profile_minimization()

### Community 9 - "attendance_service/__init__.py"
Cohesion: 0.17
Nodes (31): now_utc(), today(), _details(), _effective(), log_audit(), _policy(), _read_audit(), requested_date() (+23 more)

### Community 10 - "create_app"
Cohesion: 0.12
Nodes (21): create_app(), test_private_key_file_permissions_and_invalid_keys(), test_production_requires_external_mfa_key(), configured(), test_client_session_claims_never_enable_protected_routes(), test_configuration_classes(), test_extensions_initialize_without_database_connection(), test_health_endpoint_name_does_not_grant_access() (+13 more)

### Community 11 - "post"
Cohesion: 0.12
Nodes (35): prepare_guardian(), prove(), test_domain_audit_failure_rolls_back_academic_operations(), test_guardian_authority_revokes_live_parent_access(), test_guardian_grant_revoke_requires_exact_fresh_confirmation(), test_guardian_stale_version_cross_operation_and_expired_proof(), amendment(), configure_draft() (+27 more)

### Community 12 - "test_admin_super.py"
Cohesion: 0.13
Nodes (30): admin_env(), create(), execute(), prepare(), prove(), test_account_write_and_proposal_execution_roll_back_if_audit_fails(), test_concurrent_allocations_are_unique_and_preserve_previous_codes(), test_concurrent_last_admin_deactivations_leave_one_survivor() (+22 more)

### Community 13 - "test_api.py"
Cohesion: 0.07
Nodes (17): accounts(), app(), clients(), csrf(), fresh_code(), sign_in(), test_anonymous_requests_are_denied(), test_csrf_token_works_only_for_its_own_session() (+9 more)

### Community 14 - "identity_service.py"
Cohesion: 0.13
Nodes (33): _accepted_step(), _account_audit_fields(), account_projection(), _admin_read(), _attempt(), AuthResult, change_password(), confirmation_url() (+25 more)

### Community 15 - "security/sessions.py"
Cohesion: 0.16
Nodes (17): audit_denial(), auth_destination(), register_session_guard(), enforce_session(), authorized_transaction(), lock_security_writes(), required_phase(), SessionRejected (+9 more)

### Community 16 - "schedule_service.py"
Cohesion: 0.07
Nodes (62): directory(), ImportJob, active(), _dependent_sections(), editable_term(), _exists(), get_row(), list_resource() (+54 more)

### Community 17 - "steps"
Cohesion: 0.06
Nodes (38): env, name, runs-on, steps, concurrency, cancel-in-progress, group, run (+30 more)

### Community 18 - "sqlalchemy"
Cohesion: 0.11
Nodes (11): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+3 more)

### Community 19 - "test_schedule_conflicts.py"
Cohesion: 0.14
Nodes (30): concurrent_posts(), created_slot(), edit_values(), submit(), test_adjacency_other_day_disjoint_dates(), test_advisory_check_ajax_uses_csrf_and_saves_nothing(), test_concurrent_conflicting_creates_only_one_succeeds(), test_concurrent_revision_stale_version_rejected() (+22 more)

### Community 20 - "pytest"
Cohesion: 0.05
Nodes (44): append_audit(), seed_initial(), ensure(), test_migration_missing_owner_and_wrong_database(), test_migration_requires_separate_owner_identity(), test_populated_downgrade_preserves_history(), test_populated_session_downgrade_refused(), test_stage3_upgrade_preserves_stage2_data() (+36 more)

### Community 21 - "package.json"
Cohesion: 0.05
Nodes (43): RFC-6238, base32Decode(), DemoAccount, generateTotp(), loadDemoAccounts(), signIn(), config, dependencies (+35 more)

### Community 22 - "get"
Cohesion: 0.13
Nodes (33): AuthSession, get(), issue(), test_absolute_expiry_not_extended_by_activity(), test_admin_cookie_mfa_flags_do_not_bypass_server_mfa(), test_anonymous_production_routes_redirect_to_login(), test_authorized_transaction_rolls_back_domain_and_audit_on_failure(), test_background_poll_does_not_refresh_idle_clock() (+25 more)

### Community 23 - "test_admin_academic.py"
Cohesion: 0.07
Nodes (34): build_term(), ExactNumeric, Enrollment, PolicySubject, Assessment, AttendanceRecord, AttendanceSession, Gradebook (+26 more)

### Community 24 - "test_rules.py"
Cohesion: 0.05
Nodes (47): calculate_short_course(), format_attendance_alert_message(), format_result_published_message(), NotificationResult, _post_json(), send_notice(), AssessmentMark, attendance_summary() (+39 more)

### Community 25 - "getTranslator"
Cohesion: 0.05
Nodes (106): config, FLASK_PATHS, AttendancePage(), generateMetadata(), AcademicDashboard(), CATALOGS, generateMetadata(), Row() (+98 more)

### Community 26 - "test_family_portal.py"
Cohesion: 0.12
Nodes (20): GuardianLink, ctx(), test_active_term_and_switcher(), test_all_family_routes(), test_pdf_requires_parent_selected_child(), test_responsive_report_and_navigation(), count_audits(), publish() (+12 more)

### Community 27 - "setup.py"
Cohesion: 0.12
Nodes (27): fill_choices(), add_offering(), confirm_link(), create_link(), dashboard(), editor(), enroll(), register_profile() (+19 more)

### Community 28 - "ui_context.py"
Cohesion: 0.15
Nodes (10): academic_metrics(), super_metrics(), teacher_metrics(), _academic_admin_metrics(), build_role_navigation(), _is_active(), register_ui_context(), inject_ui_context() (+2 more)

### Community 29 - "test_production_deployment.py"
Cohesion: 0.25
Nodes (4): test_backup_and_restore_in_private_postgres(), test_compose_resolves_private_db_and_separate_secret_mounts(), test_nginx_host_template_rejects_unsafe_values(), test_production_wsgi_trusts_only_configured_edge()

### Community 30 - "grading_service/__init__.py"
Cohesion: 0.12
Nodes (55): audit(), confirm_link(), review_imported_link(), snapshot(), version_check(), assessment_scope(), calculate_k12(), class_scope() (+47 more)

### Community 31 - "conftest.py"
Cohesion: 0.12
Nodes (9): academic_fixture(), clean_application_environment(), mfa_key_file(), migrated_fixture(), model_db(), postgres_cluster(), PrivatePostgres, stage2_database() (+1 more)

### Community 32 - "admin_academic/common.py"
Cohesion: 0.42
Nodes (4): import_last_date(), import_local_time(), last_included_date(), report_decimal()

### Community 33 - "models/__init__.py"
Cohesion: 0.11
Nodes (25): AcademicYear, Classroom, Curriculum, CurriculumSubject, GradeLevel, SchoolSetting, Subject, choices() (+17 more)

### Community 34 - "role_required"
Cohesion: 0.17
Nodes (24): failure(), assessment_form(), confirm_grade_correction(), confirm_publication(), download_class_reports(), download_report(), edit_assessment(), edit_policy() (+16 more)

### Community 35 - "frontend"
Cohesion: 0.11
Nodes (18): web, HOSTNAME, NODE_ENV, PORT, SMS_BACKEND_URL, cap_drop, depends_on, environment (+10 more)

### Community 36 - "compilerOptions"
Cohesion: 0.09
Nodes (21): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+13 more)

### Community 37 - "blueprints/admin_super.py"
Cohesion: 0.18
Nodes (17): audit_logs(), confirm_action(), create_user(), dashboard(), edit_user(), _prepare(), reset_password(), settings() (+9 more)

### Community 38 - "test_idor_policies.py"
Cohesion: 0.12
Nodes (26): _actor(), can_teacher_grade_assessment(), can_teacher_manage_slot(), can_user_view_student(), _id(), student_scope(), _teacher_assignments(), _today() (+18 more)

### Community 39 - "backup"
Cohesion: 0.12
Nodes (17): cap_drop, entrypoint, environment, image, networks, profiles, read_only, secrets (+9 more)

### Community 40 - "web"
Cohesion: 0.13
Nodes (16): context, dockerfile, build, web, build, cap_drop, image, mem_limit (+8 more)

### Community 41 - "config.py"
Cohesion: 0.20
Nodes (6): BaseConfig, configure_app(), DevelopmentConfig, load_mfa_keys(), ProductionConfig, TestingConfig

### Community 42 - "local_db.py"
Cohesion: 0.29
Nodes (12): cmd_init(), cmd_seed_demo(), ensure_env_and_keys(), find_pg_bin(), main(), owner_url(), pg_is_running(), run_sql_script() (+4 more)

### Community 43 - "verified_current_user"
Cohesion: 0.29
Nodes (3): load_user(), load_verified_request(), verified_current_user()

### Community 44 - "seed_records"
Cohesion: 0.53
Nodes (5): seed_records(), ensure_account(), ensure_policy(), get_or_create(), one()

### Community 46 - "migrate"
Cohesion: 0.13
Nodes (15): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+7 more)

### Community 47 - "edit"
Cohesion: 0.40
Nodes (5): edit(), test_homeroom_requires_active_teacher_profile_and_compatible_account(), test_referenced_and_locked_setup_changes_rejected(), test_soft_archive_restore_stale_and_invalid_inputs(), values()

### Community 48 - "nginx"
Cohesion: 0.13
Nodes (15): frontend, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, condition, cap_add, cap_drop, depends_on, environment (+7 more)

### Community 49 - "nginx"
Cohesion: 0.13
Nodes (15): web, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, cap_add, cap_drop, depends_on, environment, image (+7 more)

### Community 50 - "production.py"
Cohesion: 0.11
Nodes (7): create_production_frontend_app(), __getattr__(), create_production_app(), load_signing_key(), trust_single_edge(), render_type(), __getattr__()

### Community 51 - "create_frontend_app"
Cohesion: 0.20
Nodes (3): create_frontend_app(), register_api(), __getattr__()

### Community 52 - "demo_seed.py"
Cohesion: 0.20
Nodes (5): mark_for(), publish_term(), post(), token(), weekly()

### Community 54 - "cli.py"
Cohesion: 0.23
Nodes (3): purge_import_previews_command(), register_cli(), seed_initial_command()

### Community 56 - "test_reports_localization.py"
Cohesion: 0.12
Nodes (13): main(), render(), test_empty_round_trip_and_schema_parity(), short_html(), template(), test_local_khmer_fonts_and_short_template_render(), test_missing_or_symlink_font_fails_closed(), test_pdf_rejects_invalid_exact_subject_snapshot() (+5 more)

### Community 57 - "publication_service.py"
Cohesion: 0.25
Nodes (9): _collect(), digest(), _owned(), plain(), preview(), publish(), review(), _source_versions() (+1 more)

### Community 58 - "migrate"
Cohesion: 0.14
Nodes (14): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+6 more)

### Community 59 - "secrets"
Cohesion: 0.15
Nodes (13): file, file, file, file, file, file, secrets, backup_pgpass (+5 more)

### Community 60 - "web"
Cohesion: 0.15
Nodes (13): web, build, cap_drop, image, mem_limit, networks, pids_limit, read_only (+5 more)

### Community 63 - "app/__init__.py"
Cohesion: 0.20
Nodes (3): register_transport_guard(), test_public_health_only(), test_undeclared_route_denied()

### Community 64 - "db"
Cohesion: 0.17
Nodes (12): environment, image, networks, restart, secrets, security_opt, volumes, POSTGRES_DB (+4 more)

### Community 65 - "cookie"
Cohesion: 0.11
Nodes (16): worker(), ctx(), send(), send(), worker(), cookie(), send(), stage() (+8 more)

### Community 66 - "academic_service.py"
Cohesion: 0.12
Nodes (14): Term, ClassSection, TeachingAssignment, add_offering(), class_scope(), curriculum_scope(), enrollment_scope(), resource_scope() (+6 more)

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

### Community 96 - "environment"
Cohesion: 0.24
Nodes (10): DATABASE_URL, PGPASSFILE, SMS_ENV, SMS_MFA_KEY_FILE, SMS_MIGRATION_DATABASE_URL, SMS_PROXY_IP, SMS_SECRET_KEY_FILE, TRUSTED_HOSTS (+2 more)

### Community 97 - "decorate"
Cohesion: 0.50
Nodes (4): decorate(), wrapped(), decorate(), wrapped()

### Community 98 - "blueprints/auth.py"
Cohesion: 0.12
Nodes (18): change_password(), complete(), dashboard(), login(), logout(), mfa_setup(), mfa_verify(), stale_authentication() (+10 more)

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

### Community 103 - "portal.py"
Cohesion: 0.16
Nodes (18): attendance_context(), attendance_page(), download_report(), family_page(), latest_exam(), overview(), parent_dashboard(), published_context() (+10 more)

### Community 104 - "pdf_service.py"
Cohesion: 0.27
Nodes (11): display(), download(), download_class(), _execute_worker(), _load(), _release(), render_pdf(), report_contract() (+3 more)

## Knowledge Gaps
- **4 isolated node(s):** `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN`, `RFC-6238`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 629 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `role_required()` connect `admin_academic/scheduling.py` to `role_required`, `role_required`, `admin_academic/imports.py`, `blueprints/auth.py`, `blueprints/admin_super.py`, `teacher.py`, `portal.py`, `decorate`, `security_app`, `test_authentication.py`, `test_idor_policies.py`, `auth_app`, `schedule_service.py`, `create_frontend_app`, `get`, `test_no_redirect_loop_when_auth_handlers_absent`, `setup.py`, `ui_context.py`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **What connects `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN` to the rest of the system?**
  _4 weakly-connected nodes found - possible missing edges._
- **Should `test_csv_import.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10289115646258504 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `models/__init__.py`, `security_app`, `test_authentication.py`, `config.py`, `auth_app`, `security/sessions.py`, `production.py`, `pytest`, `test_no_redirect_loop_when_auth_handlers_absent`, `cli.py`, `get`, `conftest.py`, `test_public_marker_cannot_expose_mfa`, `app/__init__.py`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Should `role_required` be split into smaller, more focused modules?**
  _Cohesion score 0.10984848484848485 - nodes in this community are weakly interconnected._
- **Why does `sign_in()` connect `test_authentication.py` to `test_csv_import.py`, `cookie`, `test_idor_policies.py`, `test_attendance_workflow.py`, `post`, `test_admin_super.py`, `test_schedule_conflicts.py`, `get`, `test_admin_academic.py`, `test_family_portal.py`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `admin_academic/scheduling.py` be split into smaller, more focused modules?**
  _Cohesion score 0.14039408866995073 - nodes in this community are weakly interconnected._