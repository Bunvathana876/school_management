# Graph Report - school_management  (2026-12-21)

## Corpus Check
- 183 files · ~223,211 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 23, .css 18, .example 5)

## Summary
- 2224 nodes · 6814 edges · 117 communities (96 shown, 21 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 215 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `9eb59639`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- test_csv_import.py
- role_required
- ui.tsx
- admin_academic/imports.py
- test_audit_transactions.py
- test_authentication.py
- teacher.py
- test_attendance_workflow.py
- User
- attendance_service/__init__.py
- create_app
- post
- test_admin_super.py
- test_api.py
- identity_service.py
- security/sessions.py
- import_service.py
- steps
- sqlalchemy
- test_schedule_conflicts.py
- test_migrations.py
- package.json
- get
- test_admin_academic.py
- test_rules.py
- PageHeader
- test_family_portal.py
- setup.py
- locale.ts
- test_production_deployment.py
- grading_service/__init__.py
- conftest.py
- services/__init__.py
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
- extensions.py
- seed_records
- Decimal
- migrate
- schedule_service.py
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
- pytest
- test_seed_initial.py
- test_app.py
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
- notification_service.py
- integrity.sh
- postcss.config.mjs
- 15-sms-host-check.sh
- environment
- test_postgresql_privileges.py
- blueprints/auth.py
- edge_net
- services
- volumes
- healthcheck
- portal.py
- pdf_service.py
- getTranslator
- app/__init__.py
- next
- overview/page.tsx
- types.ts
- api.ts
- AssessmentMark
- summary.py
- execute_admin_action
- pdf_worker.py
- verify_docker_stack.sh
- test_safe_error_pages_and_headers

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

## Communities (117 total, 21 thin omitted)

### Community 0 - "test_csv_import.py"
Cohesion: 0.10
Nodes (42): job_scope(), commit(), concurrent_commits(), worker(), csv_bytes(), ctx(), parent_csv(), person() (+34 more)

### Community 1 - "role_required"
Cohesion: 0.07
Nodes (33): academic_attendance(), academic_gradebooks(), academic_metrics(), academic_parent_links(), academic_publications(), academic_reports(), academic_resource(), csrf_token() (+25 more)

### Community 2 - "ui.tsx"
Cohesion: 0.15
Nodes (20): AcademicDashboard(), CATALOGS, generateMetadata(), Row(), Task(), SuperDashboard(), WorkspaceError(), generateMetadata() (+12 more)

### Community 3 - "admin_academic/imports.py"
Cohesion: 0.18
Nodes (8): import_preview(), import_template(), import_upload(), review_imported_link(), ImportCommitForm, ImportedLinkReviewForm, ImportForm, choice_data()

### Community 4 - "test_audit_transactions.py"
Cohesion: 0.24
Nodes (7): record_security_event(), test_audit_failure_rolls_back_domain_write(), test_default_log_audit_does_not_commit_caller(), test_denied_audit_rate_limit_is_shared_between_connections(), worker(), test_domain_and_audit_commit_together(), test_failed_domain_transaction_does_not_erase_denial()

### Community 5 - "test_authentication.py"
Cohesion: 0.12
Nodes (39): make_synthetic_account(), academic_env(), test_every_academic_route_denies_other_roles(), test_reference_setup_and_pending_mfa_denial(), test_pending_mfa_and_csrf_cannot_prepare_actions(), test_wrong_roles_cannot_reach_any_super_route(), ctx(), enrolled() (+31 more)

### Community 6 - "teacher.py"
Cohesion: 0.09
Nodes (17): gradebook(), reference(), AssessmentForm, CreateGradebookForm, GradebookActionForm, GradeCorrectionForm, GradeEntryForm, identifier() (+9 more)

### Community 7 - "test_attendance_workflow.py"
Cohesion: 0.13
Nodes (39): current(), held(), marks(), open_sheet(), path(), prepare(), prove(), test_audit_failure_rolls_back_entire_open() (+31 more)

### Community 8 - "User"
Cohesion: 0.31
Nodes (4): User, test_names_filters_pagination_and_profile_minimization(), test_populated_downgrade_preserves_history(), test_password_hashing_and_normalized_login()

### Community 9 - "attendance_service/__init__.py"
Cohesion: 0.16
Nodes (32): can_teacher_manage_slot(), now_utc(), admin_record_scope(), admin_session_scope(), correction_scope(), _details(), _effective(), log_audit() (+24 more)

### Community 10 - "create_app"
Cohesion: 0.11
Nodes (20): create_app(), test_public_marker_cannot_expose_mfa(), test_private_key_file_permissions_and_invalid_keys(), test_production_requires_external_mfa_key(), configured(), test_client_session_claims_never_enable_protected_routes(), test_extensions_initialize_without_database_connection(), test_health_endpoint_name_does_not_grant_access() (+12 more)

### Community 11 - "post"
Cohesion: 0.11
Nodes (41): prepare_guardian(), prove(), test_curriculum_new_version_and_offering_preserve_referenced_version(), test_guardian_authority_revokes_live_parent_access(), test_guardian_grant_revoke_requires_exact_fresh_confirmation(), test_guardian_stale_version_cross_operation_and_expired_proof(), test_minimal_profile_registration_compatible_account_and_no_pii_audit(), test_setup_flow_current_year_course_calendar_and_bilingual_class() (+33 more)

### Community 12 - "test_admin_super.py"
Cohesion: 0.13
Nodes (28): admin_env(), create(), execute(), prepare(), prove(), test_account_write_and_proposal_execution_roll_back_if_audit_fails(), test_concurrent_allocations_are_unique_and_preserve_previous_codes(), test_concurrent_last_admin_deactivations_leave_one_survivor() (+20 more)

### Community 13 - "test_api.py"
Cohesion: 0.07
Nodes (17): accounts(), app(), clients(), csrf(), fresh_code(), sign_in(), test_anonymous_requests_are_denied(), test_csrf_token_works_only_for_its_own_session() (+9 more)

### Community 14 - "identity_service.py"
Cohesion: 0.16
Nodes (26): _accepted_step(), account_projection(), _admin_read(), _attempt(), AuthResult, change_password(), confirmation_url(), _context() (+18 more)

### Community 15 - "security/sessions.py"
Cohesion: 0.16
Nodes (13): auth_destination(), authorized_transaction(), lock_security_writes(), required_phase(), token_digest(), validate_record(), action_digest(), enforce_step_up() (+5 more)

### Community 16 - "import_service.py"
Cohesion: 0.11
Nodes (22): editable_term(), eligible_section(), enroll(), transfer(), validate_placement(), canonical(), _cell_errors(), commit_import() (+14 more)

### Community 17 - "steps"
Cohesion: 0.05
Nodes (47): env, name, runs-on, steps, concurrency, cancel-in-progress, group, run (+39 more)

### Community 18 - "sqlalchemy"
Cohesion: 0.11
Nodes (11): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+3 more)

### Community 19 - "test_schedule_conflicts.py"
Cohesion: 0.11
Nodes (35): _safe_json(), week_start(), test_audit_rejects_secrets_nonfinite_and_naive_values(), test_clean_json_dates_decimals_are_exact(), concurrent_posts(), worker(), created_slot(), edit_values() (+27 more)

### Community 20 - "test_migrations.py"
Cohesion: 0.10
Nodes (11): AdminAction, AuthThrottle, test_migration_missing_owner_and_wrong_database(), test_migration_requires_separate_owner_identity(), test_populated_session_downgrade_refused(), test_stage3_upgrade_preserves_stage2_data(), test_stage3b_downgrade_refuses_attempt_history(), test_stage3b_upgrade_preserves_stage3a_sessions() (+3 more)

### Community 21 - "package.json"
Cohesion: 0.05
Nodes (41): RFC-6238, base32Decode(), DemoAccount, generateTotp(), lastTotpStepByUser, loadDemoAccounts(), signIn(), submitTotp() (+33 more)

### Community 22 - "get"
Cohesion: 0.13
Nodes (33): AuthSession, get(), issue(), test_absolute_expiry_not_extended_by_activity(), test_admin_cookie_mfa_flags_do_not_bypass_server_mfa(), test_anonymous_production_routes_redirect_to_login(), test_authorized_transaction_rolls_back_domain_and_audit_on_failure(), test_background_poll_does_not_refresh_idle_clock() (+25 more)

### Community 23 - "test_admin_academic.py"
Cohesion: 0.07
Nodes (27): Enrollment, StudentScore, GuardianLink, test_attendance_recurrence_and_utc_end(), test_concurrent_last_seat_only_one_insert(), worker(), test_concurrent_slot_collision_only_one_insert(), worker() (+19 more)

### Community 24 - "test_rules.py"
Cohesion: 0.15
Nodes (18): attendance_summary(), intervals_overlap(), shared_weekday(), Slot, slot_conflicts(), test_attendance_count_and_rate(), test_attendance_reject_unfinalized(), test_bad_assessments() (+10 more)

### Community 25 - "PageHeader"
Cohesion: 0.23
Nodes (22): AttendancePage(), ParentLinksPage(), PublicationsPage(), HEADERS, KHMER, LABELS, NUMERIC, RESOURCE_TITLES (+14 more)

### Community 26 - "test_family_portal.py"
Cohesion: 0.11
Nodes (21): ctx(), test_all_family_routes(), test_pdf_requires_parent_selected_child(), test_responsive_report_and_navigation(), count_audits(), publish(), stage(), test_concurrent_confirmation_is_idempotent() (+13 more)

### Community 27 - "setup.py"
Cohesion: 0.12
Nodes (25): fill_choices(), assignment_new(), add_offering(), create_link(), dashboard(), editor(), enroll(), register_profile() (+17 more)

### Community 28 - "locale.ts"
Cohesion: 0.17
Nodes (17): generateMetadata(), RootLayout(), viewport, AppShell(), ICONS, NavLinks(), SignOut(), KHMER (+9 more)

### Community 29 - "test_production_deployment.py"
Cohesion: 0.25
Nodes (4): test_backup_and_restore_in_private_postgres(), test_compose_resolves_private_db_and_separate_secret_mounts(), test_nginx_host_template_rejects_unsafe_values(), test_production_wsgi_trusts_only_configured_edge()

### Community 30 - "grading_service/__init__.py"
Cohesion: 0.12
Nodes (52): CorrectionRequest, row_scope(), assessment_scope(), calculate_k12(), class_scope(), identifier(), log_audit(), max_result_cells() (+44 more)

### Community 31 - "conftest.py"
Cohesion: 0.10
Nodes (10): academic_fixture(), clean_application_environment(), mfa_key_file(), migrated_fixture(), model_db(), postgres_cluster(), PrivatePostgres, stage2_database() (+2 more)

### Community 32 - "services/__init__.py"
Cohesion: 0.13
Nodes (11): import_last_date(), import_local_time(), last_included_date(), report_decimal(), attendance_sheet(), gradebooks(), AttendanceCorrectionForm, AttendanceForm (+3 more)

### Community 33 - "models/__init__.py"
Cohesion: 0.12
Nodes (37): build_term(), AcademicYear, Classroom, Curriculum, CurriculumSubject, GradeLevel, SchoolSetting, Subject (+29 more)

### Community 34 - "role_required"
Cohesion: 0.09
Nodes (52): failure(), page_number(), assessment_form(), confirm_grade_correction(), confirm_publication(), download_class_reports(), download_report(), edit_assessment() (+44 more)

### Community 35 - "frontend"
Cohesion: 0.11
Nodes (18): web, HOSTNAME, NODE_ENV, PORT, SMS_BACKEND_URL, cap_drop, depends_on, environment (+10 more)

### Community 36 - "compilerOptions"
Cohesion: 0.09
Nodes (21): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+13 more)

### Community 37 - "blueprints/admin_super.py"
Cohesion: 0.13
Nodes (23): audit_logs(), confirm_action(), create_user(), dashboard(), edit_user(), _prepare(), reset_password(), settings() (+15 more)

### Community 38 - "test_idor_policies.py"
Cohesion: 0.11
Nodes (25): _actor(), can_teacher_grade_assessment(), can_user_view_student(), _id(), student_scope(), _teacher_assignments(), _today(), grade() (+17 more)

### Community 39 - "backup"
Cohesion: 0.12
Nodes (17): cap_drop, entrypoint, environment, image, networks, profiles, read_only, secrets (+9 more)

### Community 40 - "web"
Cohesion: 0.13
Nodes (16): context, dockerfile, build, web, build, cap_drop, image, mem_limit (+8 more)

### Community 41 - "config.py"
Cohesion: 0.18
Nodes (7): BaseConfig, configure_app(), DevelopmentConfig, load_mfa_keys(), ProductionConfig, TestingConfig, test_configuration_classes()

### Community 42 - "local_db.py"
Cohesion: 0.22
Nodes (15): publish_term(), post(), token(), cmd_init(), cmd_seed_demo(), ensure_env_and_keys(), find_pg_bin(), main() (+7 more)

### Community 43 - "extensions.py"
Cohesion: 0.09
Nodes (12): load_user(), load_verified_request(), choices(), date_interval(), ExactNumeric, fk(), soft_removal_check(), utc_now() (+4 more)

### Community 44 - "seed_records"
Cohesion: 0.53
Nodes (5): seed_records(), ensure_account(), ensure_policy(), get_or_create(), one()

### Community 45 - "Decimal"
Cohesion: 0.17
Nodes (12): AttendanceSummary, competition_ranks(), decimal_value(), letter_grade(), _percentage(), round_average(), subject_average(), term_average() (+4 more)

### Community 46 - "migrate"
Cohesion: 0.13
Nodes (15): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+7 more)

### Community 47 - "schedule_service.py"
Cohesion: 0.22
Nodes (19): active(), safe_csv_cell(), check_slot(), create_assignment(), _dates(), editor_scope(), end_slot(), _future_cut() (+11 more)

### Community 48 - "nginx"
Cohesion: 0.13
Nodes (15): frontend, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, condition, cap_add, cap_drop, depends_on, environment (+7 more)

### Community 49 - "nginx"
Cohesion: 0.13
Nodes (15): web, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, cap_add, cap_drop, depends_on, environment, image (+7 more)

### Community 50 - "production.py"
Cohesion: 0.12
Nodes (6): create_production_frontend_app(), __getattr__(), create_production_app(), load_signing_key(), trust_single_edge(), __getattr__()

### Community 51 - "create_frontend_app"
Cohesion: 0.20
Nodes (3): create_frontend_app(), register_api(), __getattr__()

### Community 54 - "cli.py"
Cohesion: 0.22
Nodes (4): purge_import_previews_command(), register_cli(), seed_initial_command(), purge_expired_previews()

### Community 56 - "test_reports_localization.py"
Cohesion: 0.12
Nodes (15): render(), test_empty_round_trip_and_schema_parity(), ctx(), short_html(), template(), test_access_rechecked_after_render(), test_local_khmer_fonts_and_short_template_render(), test_missing_or_symlink_font_fails_closed() (+7 more)

### Community 57 - "publication_service.py"
Cohesion: 0.25
Nodes (11): TermResult, TermResultSubject, _collect(), digest(), _owned(), plain(), preview(), publish() (+3 more)

### Community 58 - "migrate"
Cohesion: 0.14
Nodes (14): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+6 more)

### Community 59 - "secrets"
Cohesion: 0.15
Nodes (13): file, file, file, file, file, file, secrets, backup_pgpass (+5 more)

### Community 60 - "web"
Cohesion: 0.15
Nodes (13): web, build, cap_drop, image, mem_limit, networks, pids_limit, read_only (+5 more)

### Community 61 - "pytest"
Cohesion: 0.21
Nodes (15): test_exact_numeric_accepts_exact_values(), test_exact_numeric_rejects_unsafe_input(), test_only_one_current_year_even_without_date_overlap(), test_profiles_independent_and_role_compatible(), test_school_settings_are_not_academic_policy(), test_stale_profile_update_rejected(), test_user_constraints_and_last_admin(), test_utc_requires_timezone() (+7 more)

### Community 62 - "test_seed_initial.py"
Cohesion: 0.16
Nodes (11): AuditLog, append_audit(), seed_initial(), ensure(), test_audit_filter_redaction_escape_and_local_date_boundaries(), test_audit_allowlist_rejects_secrets_and_unknown_fields(), test_bad_seed_password_creates_nothing(), test_bootstrap_cannot_create_second_admin() (+3 more)

### Community 64 - "db"
Cohesion: 0.17
Nodes (12): environment, image, networks, restart, secrets, security_opt, volumes, POSTGRES_DB (+4 more)

### Community 65 - "cookie"
Cohesion: 0.50
Nodes (4): test_enrollment_dates_capacity_and_concurrent_last_seat(), worker(), send(), cookie()

### Community 66 - "academic_service.py"
Cohesion: 0.13
Nodes (31): add_offering(), audit(), class_scope(), confirm_link(), curriculum_scope(), _dependent_sections(), enrollment_scope(), _exists() (+23 more)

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

### Community 81 - "notification_service.py"
Cohesion: 0.15
Nodes (8): format_attendance_alert_message(), format_result_published_message(), NotificationResult, _post_json(), send_notice(), test_attendance_summary_csv_export_utf8_bom_and_formula_guard(), test_notification_service_disabled_by_default(), test_notification_service_telegram_and_webhook_and_https_guard()

### Community 96 - "environment"
Cohesion: 0.24
Nodes (10): DATABASE_URL, PGPASSFILE, SMS_ENV, SMS_MFA_KEY_FILE, SMS_MIGRATION_DATABASE_URL, SMS_PROXY_IP, SMS_SECRET_KEY_FILE, TRUSTED_HOSTS (+2 more)

### Community 97 - "test_postgresql_privileges.py"
Cohesion: 0.18
Nodes (11): query(), test_audit_jsonb_append_and_snapshot_insert(), test_bootstrap_and_postmigration_are_idempotent(), test_failed_grant_review_rolls_back_privilege_changes(), test_grants_remove_accidental_public_and_runtime_audit_rights(), test_new_table_is_denied_before_and_after_grant_review(), test_runtime_connect_read_insert_update_and_sequence_privileges(), test_runtime_denied_dangerous_privileges() (+3 more)

### Community 98 - "blueprints/auth.py"
Cohesion: 0.16
Nodes (16): change_password(), complete(), dashboard(), login(), logout(), mfa_setup(), mfa_verify(), stale_authentication() (+8 more)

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
Cohesion: 0.30
Nodes (11): display(), download(), download_class(), _execute_worker(), _load(), _release(), render_pdf(), report_contract() (+3 more)

### Community 105 - "getTranslator"
Cohesion: 0.20
Nodes (14): generateMetadata(), generateMetadata(), generateMetadata(), generateMetadata(), ReportsPage(), generateMetadata(), generateMetadata(), PortalReportsPage() (+6 more)

### Community 106 - "app/__init__.py"
Cohesion: 0.21
Nodes (8): audit_denial(), register_session_guard(), enforce_session(), register_transport_guard(), SessionRejected, touch_activity(), VerifiedSession, verify_browser_session()

### Community 107 - "next"
Cohesion: 0.14
Nodes (9): config, FLASK_PATHS, dependencies, lucide-react@1.77.0, next@16.4.6, react@19.3.1, lucide-react, next (+1 more)

### Community 108 - "overview/page.tsx"
Cohesion: 0.23
Nodes (10): DAYS, generateMetadata(), PortalOverviewPage(), Row(), DAYS, generateMetadata(), PortalSchedulePage(), ChildSwitcher() (+2 more)

### Community 109 - "types.ts"
Cohesion: 0.21
Nodes (10): generateMetadata(), AttendanceSessionRow, AuditRow, GradebookRow, Lesson, NavItem, Page, ParentLinkRow (+2 more)

### Community 110 - "api.ts"
Cohesion: 0.24
Nodes (8): generateMetadata(), ROLE_LABELS, dynamic, WorkspaceLayout(), ApiError, apiGet(), request(), SuperMetrics

### Community 111 - "AssessmentMark"
Cohesion: 0.36
Nodes (6): calculate_short_course(), AssessmentMark, test_demo_letter_bands_at_thresholds(), test_k12_normalization_and_coefficient_weights(), test_short_course_normalizes_distinct_module_maxima(), test_short_course_weighted_percentage_and_pass_boundary()

### Community 112 - "summary.py"
Cohesion: 0.28
Nodes (3): export_student_attendance_csv(), _summary_eligible(), summary_scope()

### Community 113 - "execute_admin_action"
Cohesion: 0.28
Nodes (9): _account_audit_fields(), execute_admin_action(), _next_user_code(), normalize_login(), prepare_admin_action(), _revoke_account_access(), _validate_admin_payload(), _validate_target() (+1 more)

### Community 115 - "verify_docker_stack.sh"
Cohesion: 0.83
Nodes (3): cleanup(), dc(), verify_docker_stack.sh script

## Knowledge Gaps
- **4 isolated node(s):** `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN`, `RFC-6238`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 633 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `role_required()` connect `role_required` to `services/__init__.py`, `role_required`, `blueprints/auth.py`, `admin_academic/imports.py`, `security_app`, `blueprints/admin_super.py`, `teacher.py`, `portal.py`, `test_authentication.py`, `test_idor_policies.py`, `create_frontend_app`, `get`, `test_no_redirect_loop_when_auth_handlers_absent`, `setup.py`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **What connects `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN` to the rest of the system?**
  _4 weakly-connected nodes found - possible missing edges._
- **Should `test_csv_import.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09795918367346938 - nodes in this community are weakly interconnected._
- **Why does `StudentProfile` connect `models/__init__.py` to `test_csv_import.py`, `test_audit_transactions.py`, `test_attendance_workflow.py`, `User`, `attendance_service/__init__.py`, `post`, `test_admin_super.py`, `identity_service.py`, `import_service.py`, `get`, `test_admin_academic.py`, `grading_service/__init__.py`, `test_idor_policies.py`, `extensions.py`, `test_reports_localization.py`, `publication_service.py`, `pytest`, `test_seed_initial.py`, `cookie`, `academic_service.py`, `portal.py`, `summary.py`?**
  _High betweenness centrality (0.015) - this node is a cross-community bridge._
- **Should `role_required` be split into smaller, more focused modules?**
  _Cohesion score 0.0660377358490566 - nodes in this community are weakly interconnected._
- **Why does `sign_in()` connect `test_authentication.py` to `test_csv_import.py`, `models/__init__.py`, `test_idor_policies.py`, `test_attendance_workflow.py`, `post`, `test_admin_super.py`, `test_schedule_conflicts.py`, `get`, `test_admin_academic.py`, `test_reports_localization.py`, `test_family_portal.py`?**
  _High betweenness centrality (0.015) - this node is a cross-community bridge._
- **Should `ui.tsx` be split into smaller, more focused modules?**
  _Cohesion score 0.1476923076923077 - nodes in this community are weakly interconnected._