# Graph Report - school_management  (2026-12-15)

## Corpus Check
- 181 files · ~219,878 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 61 file(s) not represented in the graph (top: (none) 22, .css 18, .example 5)

## Summary
- 2206 nodes · 6788 edges · 109 communities (92 shown, 17 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 215 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `dcb8dc93`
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
- test_academic_integrity.py
- test_rules.py
- PageHeader
- test_family_portal.py
- setup.py
- User
- ui.tsx
- grading_service/__init__.py
- conftest.py
- locale.ts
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
- test_publication_revisions.py
- getTranslator
- test_postgresql_privileges.py
- migrate
- test_admin_academic.py
- nginx
- nginx
- production.py
- create_frontend_app
- demo_seed.py
- next
- cli.py
- overview/page.tsx
- test_reports_localization.py
- publication_service.py
- migrate
- secrets
- web
- types.ts
- api.ts
- create_app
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
- forms/academic.py
- integrity.sh
- postcss.config.mjs
- 15-sms-host-check.sh
- environment
- decorators.py
- blueprints/auth.py
- edge_net
- services
- volumes
- healthcheck
- portal.py
- pdf_service.py
- row_scope
- execute_admin_action
- test_safe_error_pages_and_headers
- test_changed_template_contract_blocks_instead_of_rewriting_history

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
- `ensure_account()` --calls--> `User`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/user.py
- `build_term()` --indirect_call--> `today()`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/services/academic_service.py
- `portal_overview()` --calls--> `log_audit()`  [INFERRED]
  frontend/integration/api.py → SMS_Thesis_V2/app/services/audit_service.py
- `cmd_init()` --calls--> `seed_initial()`  [INFERRED]
  frontend/scripts/local_db.py → SMS_Thesis_V2/app/services/seed_service.py

## Import Cycles
- None detected.

## Communities (109 total, 17 thin omitted)

### Community 0 - "test_csv_import.py"
Cohesion: 0.06
Nodes (60): ImportJob, canonical(), _cell_errors(), commit_import(), create_preview(), digest(), _duplicates(), email_key() (+52 more)

### Community 1 - "role_required"
Cohesion: 0.07
Nodes (33): academic_attendance(), academic_gradebooks(), academic_metrics(), academic_parent_links(), academic_publications(), academic_reports(), academic_resource(), csrf_token() (+25 more)

### Community 2 - "admin_academic/scheduling.py"
Cohesion: 0.13
Nodes (25): page_number(), publications(), reports(), assignment_new(), assignments(), attendance_correction(), attendance_detail(), attendance_directory() (+17 more)

### Community 3 - "admin_academic/imports.py"
Cohesion: 0.20
Nodes (9): import_preview(), import_summary(), import_template(), import_upload(), review_imported_link(), ImportCommitForm, ImportedLinkReviewForm, ImportForm (+1 more)

### Community 4 - "log_audit"
Cohesion: 0.14
Nodes (16): audit_denial(), correlation_id(), log_audit(), record_security_event(), _safe_json(), directory(), list_assignments(), test_audit_failure_rolls_back_domain_write() (+8 more)

### Community 5 - "test_authentication.py"
Cohesion: 0.13
Nodes (39): make_synthetic_account(), academic_env(), test_every_academic_route_denies_other_roles(), test_reference_setup_and_pending_mfa_denial(), test_pending_mfa_and_csrf_cannot_prepare_actions(), test_wrong_roles_cannot_reach_any_super_route(), enrolled(), record() (+31 more)

### Community 6 - "teacher.py"
Cohesion: 0.18
Nodes (10): attendance_sheet(), dashboard(), gradebook(), gradebooks(), schedule(), AttendanceCorrectionForm, AttendanceForm, ConfirmAttendanceCorrectionForm (+2 more)

### Community 7 - "test_attendance_workflow.py"
Cohesion: 0.13
Nodes (37): current(), held(), marks(), open_sheet(), path(), policy_variant(), prepare(), prove() (+29 more)

### Community 8 - "extensions.py"
Cohesion: 0.10
Nodes (10): load_user(), load_verified_request(), choices(), date_interval(), ExactNumeric, fk(), utc_now(), UTCDateTime (+2 more)

### Community 9 - "attendance_service/__init__.py"
Cohesion: 0.13
Nodes (33): can_teacher_manage_slot(), admin_record_scope(), admin_session_scope(), correction_scope(), _details(), _effective(), log_audit(), _policy() (+25 more)

### Community 10 - "create_app"
Cohesion: 0.14
Nodes (16): test_production_requires_external_mfa_key(), configured(), test_client_session_claims_never_enable_protected_routes(), test_configuration_classes(), test_extensions_initialize_without_database_connection(), test_health_endpoint_name_does_not_grant_access(), test_invalid_configuration_fails_closed(), test_minimum_secret_boundary() (+8 more)

### Community 11 - "post"
Cohesion: 0.13
Nodes (38): prepare_guardian(), prove(), test_curriculum_new_version_and_offering_preserve_referenced_version(), test_guardian_authority_revokes_live_parent_access(), test_guardian_grant_revoke_requires_exact_fresh_confirmation(), test_guardian_stale_version_cross_operation_and_expired_proof(), test_minimal_profile_registration_compatible_account_and_no_pii_audit(), test_setup_flow_current_year_course_calendar_and_bilingual_class() (+30 more)

### Community 12 - "test_admin_super.py"
Cohesion: 0.12
Nodes (31): admin_env(), create(), execute(), prepare(), prove(), test_account_write_and_proposal_execution_roll_back_if_audit_fails(), test_audit_filter_redaction_escape_and_local_date_boundaries(), test_concurrent_allocations_are_unique_and_preserve_previous_codes() (+23 more)

### Community 13 - "test_api.py"
Cohesion: 0.07
Nodes (17): accounts(), app(), clients(), csrf(), fresh_code(), sign_in(), test_anonymous_requests_are_denied(), test_csrf_token_works_only_for_its_own_session() (+9 more)

### Community 14 - "identity_service.py"
Cohesion: 0.16
Nodes (26): _accepted_step(), account_projection(), _admin_read(), _attempt(), AuthResult, change_password(), confirmation_url(), _context() (+18 more)

### Community 15 - "security/sessions.py"
Cohesion: 0.14
Nodes (17): auth_destination(), register_session_guard(), enforce_session(), authorized_transaction(), lock_security_writes(), required_phase(), token_digest(), touch_activity() (+9 more)

### Community 16 - "schedule_service.py"
Cohesion: 0.19
Nodes (22): today(), safe_csv_cell(), check_slot(), _close(), create_assignment(), _dates(), editor_context(), editor_scope() (+14 more)

### Community 17 - "steps"
Cohesion: 0.06
Nodes (38): env, name, runs-on, steps, concurrency, cancel-in-progress, group, run (+30 more)

### Community 18 - "sqlalchemy"
Cohesion: 0.11
Nodes (11): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+3 more)

### Community 19 - "test_schedule_conflicts.py"
Cohesion: 0.07
Nodes (38): export_student_attendance_csv(), format_attendance_alert_message(), format_result_published_message(), NotificationResult, _post_json(), send_notice(), week_start(), test_attendance_summary_csv_export_utf8_bom_and_formula_guard() (+30 more)

### Community 20 - "pytest"
Cohesion: 0.07
Nodes (35): SchoolSetting, AuditLog, AdminAction, AuthThrottle, append_audit(), seed_initial(), ensure(), test_migration_missing_owner_and_wrong_database() (+27 more)

### Community 21 - "package.json"
Cohesion: 0.06
Nodes (39): RFC-6238, base32Decode(), DemoAccount, generateTotp(), loadDemoAccounts(), signIn(), config, react-dom@19.3.1 (+31 more)

### Community 22 - "get"
Cohesion: 0.13
Nodes (33): AuthSession, get(), issue(), test_absolute_expiry_not_extended_by_activity(), test_admin_cookie_mfa_flags_do_not_bypass_server_mfa(), test_anonymous_production_routes_redirect_to_login(), test_authorized_transaction_rolls_back_domain_and_audit_on_failure(), test_background_poll_does_not_refresh_idle_clock() (+25 more)

### Community 23 - "test_academic_integrity.py"
Cohesion: 0.08
Nodes (13): Enrollment, test_attendance_recurrence_and_utc_end(), test_concurrent_last_seat_only_one_insert(), worker(), test_concurrent_slot_collision_only_one_insert(), worker(), test_last_super_admin_concurrent_changes(), test_locked_term_blocks_operational_insert() (+5 more)

### Community 24 - "test_rules.py"
Cohesion: 0.08
Nodes (38): AssessmentMark, attendance_summary(), AttendanceSummary, competition_ranks(), decimal_value(), intervals_overlap(), letter_grade(), _percentage() (+30 more)

### Community 25 - "PageHeader"
Cohesion: 0.23
Nodes (22): AttendancePage(), ParentLinksPage(), PublicationsPage(), HEADERS, KHMER, LABELS, NUMERIC, RESOURCE_TITLES (+14 more)

### Community 26 - "test_family_portal.py"
Cohesion: 0.15
Nodes (15): GuardianLink, ctx(), test_active_term_and_switcher(), test_all_family_routes(), test_pdf_requires_parent_selected_child(), test_responsive_report_and_navigation(), publish(), test_publish_and_generate_snapshot_pdf() (+7 more)

### Community 27 - "setup.py"
Cohesion: 0.15
Nodes (19): fill_choices(), import_last_date(), import_local_time(), last_included_date(), report_decimal(), add_offering(), create_link(), dashboard() (+11 more)

### Community 28 - "User"
Cohesion: 0.36
Nodes (3): User, test_populated_downgrade_preserves_history(), test_password_hashing_and_normalized_login()

### Community 29 - "ui.tsx"
Cohesion: 0.15
Nodes (20): AcademicDashboard(), CATALOGS, generateMetadata(), Row(), Task(), SuperDashboard(), WorkspaceError(), generateMetadata() (+12 more)

### Community 30 - "grading_service/__init__.py"
Cohesion: 0.13
Nodes (47): CorrectionRequest, now_utc(), calculate_k12(), calculate_short_course(), identifier(), log_audit(), max_result_cells(), number() (+39 more)

### Community 31 - "conftest.py"
Cohesion: 0.10
Nodes (10): academic_fixture(), clean_application_environment(), mfa_key_file(), migrated_fixture(), model_db(), postgres_cluster(), PrivatePostgres, stage2_database() (+2 more)

### Community 32 - "locale.ts"
Cohesion: 0.17
Nodes (17): generateMetadata(), RootLayout(), viewport, AppShell(), ICONS, NavLinks(), SignOut(), KHMER (+9 more)

### Community 33 - "models/__init__.py"
Cohesion: 0.18
Nodes (19): AcademicYear, Classroom, Curriculum, CurriculumSubject, GradeLevel, Subject, Term, Identity (+11 more)

### Community 34 - "role_required"
Cohesion: 0.10
Nodes (36): failure(), assessment_form(), confirm_grade_correction(), confirm_publication(), download_class_reports(), download_report(), edit_assessment(), edit_policy() (+28 more)

### Community 35 - "frontend"
Cohesion: 0.11
Nodes (18): web, HOSTNAME, NODE_ENV, PORT, SMS_BACKEND_URL, cap_drop, depends_on, environment (+10 more)

### Community 36 - "compilerOptions"
Cohesion: 0.09
Nodes (21): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+13 more)

### Community 37 - "blueprints/admin_super.py"
Cohesion: 0.17
Nodes (18): audit_logs(), confirm_action(), create_user(), dashboard(), edit_user(), _prepare(), reset_password(), settings() (+10 more)

### Community 38 - "test_idor_policies.py"
Cohesion: 0.12
Nodes (24): _actor(), can_teacher_grade_assessment(), can_user_view_student(), _id(), student_scope(), _teacher_assignments(), _today(), grade() (+16 more)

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
Cohesion: 0.18
Nodes (16): cmd_init(), cmd_seed_demo(), ensure_env_and_keys(), find_pg_bin(), main(), owner_url(), pg_is_running(), run_sql_script() (+8 more)

### Community 43 - "test_publication_revisions.py"
Cohesion: 0.15
Nodes (25): build_term(), ClassSection, TeachingAssignment, PolicySubject, Assessment, AttendanceRecord, AttendanceSession, Gradebook (+17 more)

### Community 44 - "getTranslator"
Cohesion: 0.20
Nodes (14): generateMetadata(), generateMetadata(), generateMetadata(), generateMetadata(), ReportsPage(), generateMetadata(), generateMetadata(), PortalReportsPage() (+6 more)

### Community 45 - "test_postgresql_privileges.py"
Cohesion: 0.16
Nodes (11): query(), test_audit_jsonb_append_and_snapshot_insert(), test_bootstrap_and_postmigration_are_idempotent(), test_failed_grant_review_rolls_back_privilege_changes(), test_grants_remove_accidental_public_and_runtime_audit_rights(), test_new_table_is_denied_before_and_after_grant_review(), test_runtime_connect_read_insert_update_and_sequence_privileges(), test_runtime_denied_dangerous_privileges() (+3 more)

### Community 46 - "migrate"
Cohesion: 0.13
Nodes (15): depends_on, condition, db, cap_drop, command, depends_on, image, networks (+7 more)

### Community 47 - "test_admin_academic.py"
Cohesion: 0.24
Nodes (12): destination(), edit(), test_calendar_overlap_bounds_and_pagination(), test_domain_audit_failure_rolls_back_academic_operations(), test_enrollment_dates_capacity_and_concurrent_last_seat(), test_future_ended_segments_still_take_capacity_and_boundary_is_adjacent(), test_homeroom_requires_active_teacher_profile_and_compatible_account(), test_locked_term_denies_classes_enrollment_and_transfer() (+4 more)

### Community 48 - "nginx"
Cohesion: 0.13
Nodes (15): frontend, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, condition, cap_add, cap_drop, depends_on, environment (+7 more)

### Community 49 - "nginx"
Cohesion: 0.13
Nodes (15): web, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, cap_add, cap_drop, depends_on, environment, image (+7 more)

### Community 50 - "production.py"
Cohesion: 0.12
Nodes (7): create_production_frontend_app(), __getattr__(), create_production_app(), load_signing_key(), trust_single_edge(), render_type(), __getattr__()

### Community 51 - "create_frontend_app"
Cohesion: 0.19
Nodes (3): create_frontend_app(), register_api(), __getattr__()

### Community 52 - "demo_seed.py"
Cohesion: 0.14
Nodes (10): mark_for(), publish_term(), post(), token(), seed_records(), ensure_account(), ensure_policy(), get_or_create() (+2 more)

### Community 53 - "next"
Cohesion: 0.14
Nodes (9): config, FLASK_PATHS, dependencies, lucide-react@1.77.0, next@16.4.6, react@19.3.1, lucide-react, next (+1 more)

### Community 54 - "cli.py"
Cohesion: 0.23
Nodes (3): purge_import_previews_command(), register_cli(), seed_initial_command()

### Community 55 - "overview/page.tsx"
Cohesion: 0.23
Nodes (10): DAYS, generateMetadata(), PortalOverviewPage(), Row(), DAYS, generateMetadata(), PortalSchedulePage(), ChildSwitcher() (+2 more)

### Community 56 - "test_reports_localization.py"
Cohesion: 0.12
Nodes (14): main(), render(), test_empty_round_trip_and_schema_parity(), short_html(), template(), test_local_khmer_fonts_and_short_template_render(), test_missing_or_symlink_font_fails_closed(), test_pdf_rejects_invalid_exact_subject_snapshot() (+6 more)

### Community 57 - "publication_service.py"
Cohesion: 0.23
Nodes (12): ResultPublication, TermResult, TermResultSubject, _collect(), digest(), _owned(), plain(), preview() (+4 more)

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

### Community 63 - "create_app"
Cohesion: 0.11
Nodes (9): create_app(), register_transport_guard(), test_public_health_only(), test_undeclared_route_denied(), test_no_redirect_loop_when_auth_handlers_absent(), test_public_marker_cannot_expose_mfa(), test_private_key_file_permissions_and_invalid_keys(), test_login_helper_never_trusts_cookie_identity() (+1 more)

### Community 64 - "db"
Cohesion: 0.17
Nodes (12): environment, image, networks, restart, secrets, security_opt, volumes, POSTGRES_DB (+4 more)

### Community 65 - "cookie"
Cohesion: 0.18
Nodes (10): worker(), ctx(), test_concurrent_correction_confirmation_is_idempotent(), send(), send(), worker(), cookie(), send() (+2 more)

### Community 66 - "academic_service.py"
Cohesion: 0.19
Nodes (27): active(), add_offering(), audit(), confirm_link(), _dependent_sections(), editable_term(), _exists(), get_row() (+19 more)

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

### Community 81 - "forms/academic.py"
Cohesion: 0.11
Nodes (13): ActiveForm, CurriculumForm, EditorForm, GradeForm, reference(), RoomForm, SectionForm, SubjectForm (+5 more)

### Community 96 - "environment"
Cohesion: 0.24
Nodes (10): DATABASE_URL, PGPASSFILE, SMS_ENV, SMS_MFA_KEY_FILE, SMS_MIGRATION_DATABASE_URL, SMS_PROXY_IP, SMS_SECRET_KEY_FILE, TRUSTED_HOSTS (+2 more)

### Community 97 - "decorators.py"
Cohesion: 0.22
Nodes (7): decorate(), _declare(), public(), decorate(), wrapped(), decorate(), wrapped()

### Community 98 - "blueprints/auth.py"
Cohesion: 0.17
Nodes (15): change_password(), complete(), dashboard(), login(), logout(), mfa_setup(), mfa_verify(), stale_authentication() (+7 more)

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
Cohesion: 0.19
Nodes (15): attendance_context(), attendance_page(), download_report(), family_page(), latest_exam(), overview(), parent_dashboard(), published_context() (+7 more)

### Community 104 - "pdf_service.py"
Cohesion: 0.19
Nodes (16): version(), report_scope(), class_scope(), display(), download(), download_class(), _execute_worker(), _load() (+8 more)

### Community 105 - "row_scope"
Cohesion: 0.20
Nodes (10): class_scope(), curriculum_scope(), enrollment_scope(), resource_scope(), row_scope(), assessment_scope(), class_scope(), policy_scope() (+2 more)

### Community 106 - "execute_admin_action"
Cohesion: 0.32
Nodes (8): _account_audit_fields(), execute_admin_action(), _next_user_code(), normalize_login(), prepare_admin_action(), _revoke_account_access(), _validate_admin_payload(), _validate_target()

## Knowledge Gaps
- **4 isolated node(s):** `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN`, `RFC-6238`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 627 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `role_required()` connect `admin_academic/scheduling.py` to `role_required`, `role_required`, `admin_academic/imports.py`, `blueprints/auth.py`, `blueprints/admin_super.py`, `teacher.py`, `portal.py`, `decorators.py`, `security_app`, `test_authentication.py`, `test_idor_policies.py`, `create_frontend_app`, `get`, `setup.py`, `create_app`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **What connects `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN` to the rest of the system?**
  _4 weakly-connected nodes found - possible missing edges._
- **Should `test_csv_import.py` be split into smaller, more focused modules?**
  _Cohesion score 0.059940059940059943 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `models/__init__.py`, `role_required`, `security_app`, `test_authentication.py`, `config.py`, `create_app`, `test_safe_error_pages_and_headers`, `test_postgresql_privileges.py`, `security/sessions.py`, `production.py`, `cli.py`, `get`, `conftest.py`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Should `role_required` be split into smaller, more focused modules?**
  _Cohesion score 0.07020408163265306 - nodes in this community are weakly interconnected._
- **Why does `sign_in()` connect `test_authentication.py` to `test_csv_import.py`, `cookie`, `admin_academic/scheduling.py`, `test_idor_policies.py`, `test_attendance_workflow.py`, `post`, `test_admin_super.py`, `test_publication_revisions.py`, `test_admin_academic.py`, `test_schedule_conflicts.py`, `get`, `test_reports_localization.py`, `test_family_portal.py`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `admin_academic/scheduling.py` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._