# Graph Report - school_management  (2026-12-15)

## Corpus Check
- 160 files · ~214,879 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 55 file(s) not represented in the graph (top: (none) 18, .css 18, .example 4)

## Summary
- 1933 nodes · 6141 edges · 96 communities (80 shown, 16 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 213 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `04c11ab1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- test_csv_import.py
- role_required
- admin_academic.py
- grading_service.py
- models/__init__.py
- test_authentication.py
- teacher.py
- test_attendance_workflow.py
- extensions.py
- audit_service.py
- create_app
- post
- test_admin_super.py
- test_api.py
- identity_service.py
- test_auth_zerotrust.py
- academic_service.py
- attendance_service.py
- sqlalchemy
- test_schedule_conflicts.py
- pytest
- package.json
- test_publication_revisions.py
- test_academic_integrity.py
- test_idor_policies.py
- PageHeader
- test_reports_localization.py
- forms/academic.py
- blueprints/auth.py
- ui.tsx
- test_rules.py
- conftest.py
- locale.ts
- schedule_service.py
- decorators.py
- Decimal
- compilerOptions
- blueprints/admin_super.py
- portal.py
- test_migrations.py
- test_family_portal.py
- config.py
- local_db.py
- pdf_service.py
- getTranslator
- test_postgresql_privileges.py
- test_audit_transactions.py
- test_admin_academic.py
- AssessmentMark
- nginx
- production.py
- create_frontend_app
- demo_seed.py
- next
- cli.py
- overview/page.tsx
- row_scope
- log_audit
- migrate
- secrets
- web
- types.ts
- api.ts
- app/__init__.py
- db
- cookie
- test_production_deployment.py
- security_app
- backup
- options
- environment
- User
- edge_net
- docker-compose.yml
- volumes
- environment
- healthcheck
- _actor
- backup_db.sh
- publish_term
- test_backend.sh
- auth_app
- integrity.sh
- postcss.config.mjs
- 15-sms-host-check.sh

## God Nodes (most connected - your core abstractions)
1. `role_required()` - 102 edges
2. `post()` - 93 edges
3. `get()` - 74 edges
4. `sign_in()` - 61 edges
5. `log_audit()` - 55 edges
6. `object_required()` - 54 edges
7. `getTranslator()` - 48 edges
8. `csrf()` - 47 edges
9. `create_app()` - 46 edges
10. `Identity` - 45 edges

## Surprising Connections (you probably didn't know these)
- `seed_records()` --calls--> `SchoolSetting`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/academic.py
- `build_term()` --calls--> `TimetableSlot`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/scheduling.py
- `ensure_account()` --calls--> `User`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/models/user.py
- `build_term()` --indirect_call--> `today()`  [INFERRED]
  frontend/scripts/demo_seed.py → SMS_Thesis_V2/app/services/academic_service.py
- `cmd_init()` --calls--> `seed_initial()`  [INFERRED]
  frontend/scripts/local_db.py → SMS_Thesis_V2/app/services/seed_service.py

## Import Cycles
- None detected.

## Communities (96 total, 16 thin omitted)

### Community 0 - "test_csv_import.py"
Cohesion: 0.06
Nodes (60): canonical(), _cell_errors(), commit_import(), create_preview(), digest(), _duplicates(), email_key(), expire_previews() (+52 more)

### Community 1 - "role_required"
Cohesion: 0.07
Nodes (56): academic_attendance(), academic_gradebooks(), academic_metrics(), academic_parent_links(), academic_publications(), academic_reports(), academic_resource(), csrf_token() (+48 more)

### Community 2 - "admin_academic.py"
Cohesion: 0.13
Nodes (43): add_offering(), assessment_form(), assignment_new(), attendance_correction(), confirm_attendance_correction(), confirm_grade_correction(), confirm_link(), confirm_publication() (+35 more)

### Community 3 - "grading_service.py"
Cohesion: 0.15
Nodes (42): snapshot(), version_check(), _text(), apply_correction(), assessment_editor(), available_assignments(), _book(), book_scope() (+34 more)

### Community 4 - "models/__init__.py"
Cohesion: 0.15
Nodes (25): AcademicYear, Classroom, Curriculum, CurriculumSubject, GradeLevel, SchoolSetting, Subject, Term (+17 more)

### Community 5 - "test_authentication.py"
Cohesion: 0.13
Nodes (40): _decrypt(), make_synthetic_account(), academic_env(), test_every_academic_route_denies_other_roles(), test_reference_setup_and_pending_mfa_denial(), enrolled(), record(), sign_in() (+32 more)

### Community 6 - "teacher.py"
Cohesion: 0.07
Nodes (20): attendance_sheet(), gradebook(), reference(), AttendanceCorrectionForm, AttendanceForm, ConfirmAttendanceCorrectionForm, MarkForm, OpenAttendanceForm (+12 more)

### Community 7 - "test_attendance_workflow.py"
Cohesion: 0.13
Nodes (39): current(), held(), marks(), open_sheet(), path(), policy_variant(), prepare(), prove() (+31 more)

### Community 8 - "extensions.py"
Cohesion: 0.08
Nodes (14): load_user(), load_verified_request(), AuditLog, choices(), date_interval(), ExactNumeric, fk(), utc_now() (+6 more)

### Community 9 - "audit_service.py"
Cohesion: 0.11
Nodes (21): wrapped(), audit_denial(), auth_destination(), register_session_guard(), enforce_session(), authorized_transaction(), lock_security_writes(), required_phase() (+13 more)

### Community 10 - "create_app"
Cohesion: 0.09
Nodes (26): create_app(), teacher(), request_while_revoking(), test_no_redirect_loop_when_auth_handlers_absent(), test_public_marker_cannot_expose_mfa(), test_private_key_file_permissions_and_invalid_keys(), test_production_requires_external_mfa_key(), configured() (+18 more)

### Community 11 - "post"
Cohesion: 0.13
Nodes (36): prepare_guardian(), prove(), test_curriculum_new_version_and_offering_preserve_referenced_version(), test_guardian_authority_revokes_live_parent_access(), test_guardian_grant_revoke_requires_exact_fresh_confirmation(), test_guardian_stale_version_cross_operation_and_expired_proof(), test_minimal_profile_registration_compatible_account_and_no_pii_audit(), test_setup_flow_current_year_course_calendar_and_bilingual_class() (+28 more)

### Community 12 - "test_admin_super.py"
Cohesion: 0.11
Nodes (31): admin_env(), create(), execute(), prepare(), prove(), test_account_write_and_proposal_execution_roll_back_if_audit_fails(), test_audit_filter_redaction_escape_and_local_date_boundaries(), test_concurrent_allocations_are_unique_and_preserve_previous_codes() (+23 more)

### Community 13 - "test_api.py"
Cohesion: 0.07
Nodes (17): accounts(), app(), clients(), csrf(), fresh_code(), sign_in(), test_anonymous_requests_are_denied(), test_csrf_token_works_only_for_its_own_session() (+9 more)

### Community 14 - "identity_service.py"
Cohesion: 0.14
Nodes (30): token_digest(), _accepted_step(), _account_audit_fields(), _attempt(), AuthResult, change_password(), confirmation_url(), _context() (+22 more)

### Community 15 - "test_auth_zerotrust.py"
Cohesion: 0.11
Nodes (30): issue(), test_absolute_expiry_not_extended_by_activity(), test_admin_cookie_mfa_flags_do_not_bypass_server_mfa(), test_anonymous_production_routes_redirect_to_login(), test_authorized_transaction_rolls_back_domain_and_audit_on_failure(), test_background_poll_does_not_refresh_idle_clock(), test_concurrent_revocation_cannot_be_undone_by_activity(), test_cookie_step_up_timestamp_cannot_grant_access() (+22 more)

### Community 16 - "academic_service.py"
Cohesion: 0.16
Nodes (26): active(), add_offering(), audit(), choice_data(), confirm_link(), _dependent_sections(), editable_term(), _exists() (+18 more)

### Community 17 - "attendance_service.py"
Cohesion: 0.16
Nodes (29): can_teacher_manage_slot(), now_utc(), admin_sheet(), apply_correction(), calculate_student_attendance(), _calculate_student_attendance(), _correction_base(), correction_editor() (+21 more)

### Community 18 - "sqlalchemy"
Cohesion: 0.11
Nodes (11): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+3 more)

### Community 19 - "test_schedule_conflicts.py"
Cohesion: 0.14
Nodes (28): concurrent_posts(), created_slot(), edit_values(), submit(), test_adjacency_other_day_disjoint_dates(), test_advisory_check_ajax_uses_csrf_and_saves_nothing(), test_concurrent_conflicting_creates_only_one_succeeds(), test_concurrent_revision_stale_version_rejected() (+20 more)

### Community 20 - "pytest"
Cohesion: 0.13
Nodes (24): append_audit(), seed_initial(), ensure(), test_exact_numeric_accepts_exact_values(), test_exact_numeric_rejects_unsafe_input(), test_only_one_current_year_even_without_date_overlap(), test_profiles_independent_and_role_compatible(), test_school_settings_are_not_academic_policy() (+16 more)

### Community 21 - "package.json"
Cohesion: 0.08
Nodes (30): config, react-dom@19.3.1, devDependencies, eslint@10.15.0, eslint-config-next@16.4.6, tailwindcss@4.3.5, @tailwindcss/postcss@4.3.5, @types/node@26.6.6 (+22 more)

### Community 22 - "test_publication_revisions.py"
Cohesion: 0.15
Nodes (22): build_term(), TeachingAssignment, PolicySubject, Assessment, AttendanceRecord, AttendanceSession, Gradebook, StudentScore (+14 more)

### Community 23 - "test_academic_integrity.py"
Cohesion: 0.09
Nodes (16): Enrollment, GuardianLink, TimetableSlot, test_attendance_recurrence_and_utc_end(), test_concurrent_last_seat_only_one_insert(), worker(), test_concurrent_slot_collision_only_one_insert(), worker() (+8 more)

### Community 24 - "test_idor_policies.py"
Cohesion: 0.11
Nodes (24): can_teacher_grade_assessment(), can_user_view_student(), _id(), student_scope(), _teacher_assignments(), _today(), grade(), policy_fixture() (+16 more)

### Community 25 - "PageHeader"
Cohesion: 0.23
Nodes (22): AttendancePage(), ParentLinksPage(), PublicationsPage(), HEADERS, KHMER, LABELS, NUMERIC, RESOURCE_TITLES (+14 more)

### Community 26 - "test_reports_localization.py"
Cohesion: 0.11
Nodes (15): main(), render(), test_empty_round_trip_and_schema_parity(), short_html(), template(), test_access_rechecked_after_render(), test_local_khmer_fonts_and_short_template_render(), test_missing_or_symlink_font_fails_closed() (+7 more)

### Community 27 - "forms/academic.py"
Cohesion: 0.12
Nodes (18): ActiveForm, ConfirmationForm, CurriculumForm, EditorForm, EnrollmentForm, GradeForm, LinkForm, OfferingForm (+10 more)

### Community 28 - "blueprints/auth.py"
Cohesion: 0.18
Nodes (14): change_password(), complete(), login(), logout(), mfa_setup(), mfa_verify(), stale_authentication(), step_up_verify() (+6 more)

### Community 29 - "ui.tsx"
Cohesion: 0.15
Nodes (20): AcademicDashboard(), CATALOGS, generateMetadata(), Row(), Task(), SuperDashboard(), WorkspaceError(), generateMetadata() (+12 more)

### Community 30 - "test_rules.py"
Cohesion: 0.15
Nodes (18): attendance_summary(), intervals_overlap(), shared_weekday(), Slot, slot_conflicts(), test_attendance_count_and_rate(), test_attendance_reject_unfinalized(), test_bad_assessments() (+10 more)

### Community 31 - "conftest.py"
Cohesion: 0.12
Nodes (10): academic_fixture(), clean_application_environment(), mfa_key_file(), migrated_fixture(), model_db(), postgres_cluster(), PrivatePostgres, stage2_database() (+2 more)

### Community 32 - "locale.ts"
Cohesion: 0.17
Nodes (17): generateMetadata(), RootLayout(), viewport, AppShell(), ICONS, NavLinks(), SignOut(), KHMER (+9 more)

### Community 33 - "schedule_service.py"
Cohesion: 0.20
Nodes (21): check_slot(), _close(), create_assignment(), _dates(), editor_context(), editor_scope(), end_slot(), _future_cut() (+13 more)

### Community 34 - "decorators.py"
Cohesion: 0.11
Nodes (12): _academic_admin_metrics(), build_role_navigation(), _is_active(), register_ui_context(), inject_ui_context(), _super_admin_metrics(), _teacher_metrics(), decorate() (+4 more)

### Community 35 - "Decimal"
Cohesion: 0.18
Nodes (11): AttendanceSummary, competition_ranks(), decimal_value(), letter_grade(), _percentage(), round_average(), subject_average(), term_average() (+3 more)

### Community 36 - "compilerOptions"
Cohesion: 0.09
Nodes (21): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+13 more)

### Community 37 - "blueprints/admin_super.py"
Cohesion: 0.20
Nodes (15): audit_logs(), confirm_action(), create_user(), edit_user(), _prepare(), reset_password(), settings(), users() (+7 more)

### Community 38 - "portal.py"
Cohesion: 0.16
Nodes (18): attendance_context(), attendance_page(), download_report(), family_page(), latest_exam(), overview(), parent_dashboard(), published_context() (+10 more)

### Community 39 - "test_migrations.py"
Cohesion: 0.10
Nodes (11): AdminAction, AuthThrottle, test_migration_missing_owner_and_wrong_database(), test_migration_requires_separate_owner_identity(), test_populated_session_downgrade_refused(), test_stage3_upgrade_preserves_stage2_data(), test_stage3b_downgrade_refuses_attempt_history(), test_stage3b_upgrade_preserves_stage3a_sessions() (+3 more)

### Community 40 - "test_family_portal.py"
Cohesion: 0.13
Nodes (14): ctx(), test_all_family_routes(), test_pdf_requires_parent_selected_child(), test_responsive_report_and_navigation(), publish(), test_publish_and_generate_snapshot_pdf(), test_runtime_snapshot_immutability_and_populated_downgrade(), ctx() (+6 more)

### Community 41 - "config.py"
Cohesion: 0.14
Nodes (6): BaseConfig, configure_app(), DevelopmentConfig, load_mfa_keys(), ProductionConfig, TestingConfig

### Community 42 - "local_db.py"
Cohesion: 0.28
Nodes (12): cmd_init(), cmd_seed_demo(), ensure_env_and_keys(), find_pg_bin(), main(), owner_url(), pg_is_running(), run_sql_script() (+4 more)

### Community 43 - "pdf_service.py"
Cohesion: 0.21
Nodes (13): version(), identifier(), display(), download(), download_class(), _execute_worker(), _load(), _release() (+5 more)

### Community 44 - "getTranslator"
Cohesion: 0.20
Nodes (14): generateMetadata(), generateMetadata(), generateMetadata(), generateMetadata(), ReportsPage(), generateMetadata(), generateMetadata(), PortalReportsPage() (+6 more)

### Community 45 - "test_postgresql_privileges.py"
Cohesion: 0.19
Nodes (10): query(), test_audit_jsonb_append_and_snapshot_insert(), test_bootstrap_and_postmigration_are_idempotent(), test_failed_grant_review_rolls_back_privilege_changes(), test_grants_remove_accidental_public_and_runtime_audit_rights(), test_new_table_is_denied_before_and_after_grant_review(), test_runtime_connect_read_insert_update_and_sequence_privileges(), test_runtime_denied_dangerous_privileges() (+2 more)

### Community 46 - "test_audit_transactions.py"
Cohesion: 0.17
Nodes (11): record_security_event(), _safe_json(), test_audit_failure_rolls_back_domain_write(), test_audit_rejects_secrets_nonfinite_and_naive_values(), test_clean_json_dates_decimals_are_exact(), test_default_log_audit_does_not_commit_caller(), test_denied_audit_rate_limit_is_shared_between_connections(), worker() (+3 more)

### Community 47 - "test_admin_academic.py"
Cohesion: 0.25
Nodes (12): ClassSection, destination(), edit(), test_calendar_overlap_bounds_and_pagination(), test_domain_audit_failure_rolls_back_academic_operations(), test_future_ended_segments_still_take_capacity_and_boundary_is_adjacent(), test_homeroom_requires_active_teacher_profile_and_compatible_account(), test_locked_term_denies_classes_enrollment_and_transfer() (+4 more)

### Community 48 - "AssessmentMark"
Cohesion: 0.25
Nodes (10): calculate_k12(), calculate_short_course(), AssessmentMark, test_demo_letter_bands_at_thresholds(), test_k12_normalization_and_coefficient_weights(), test_short_course_normalizes_distinct_module_maxima(), test_short_course_weighted_percentage_and_pass_boundary(), test_calculation_examples_and_course_separation() (+2 more)

### Community 49 - "nginx"
Cohesion: 0.13
Nodes (15): web, NGINX_ENVSUBST_FILTER, SMS_PUBLIC_HOST, cap_add, cap_drop, depends_on, environment, image (+7 more)

### Community 50 - "production.py"
Cohesion: 0.19
Nodes (4): create_production_app(), load_signing_key(), trust_single_edge(), __getattr__()

### Community 51 - "create_frontend_app"
Cohesion: 0.20
Nodes (3): create_frontend_app(), register_api(), __getattr__()

### Community 52 - "demo_seed.py"
Cohesion: 0.18
Nodes (7): mark_for(), seed_records(), ensure_account(), ensure_policy(), get_or_create(), one(), weekly()

### Community 53 - "next"
Cohesion: 0.14
Nodes (9): config, FLASK_PATHS, dependencies, lucide-react@1.77.0, next@16.4.6, react@19.3.1, lucide-react, next (+1 more)

### Community 54 - "cli.py"
Cohesion: 0.23
Nodes (4): purge_import_previews_command(), register_cli(), seed_initial_command(), command

### Community 55 - "overview/page.tsx"
Cohesion: 0.23
Nodes (10): DAYS, generateMetadata(), PortalOverviewPage(), Row(), DAYS, generateMetadata(), PortalSchedulePage(), ChildSwitcher() (+2 more)

### Community 56 - "row_scope"
Cohesion: 0.15
Nodes (13): class_scope(), curriculum_scope(), enrollment_scope(), resource_scope(), row_scope(), admin_record_scope(), admin_session_scope(), assessment_scope() (+5 more)

### Community 57 - "log_audit"
Cohesion: 0.19
Nodes (11): log_audit(), _collect(), digest(), directory(), _owned(), plain(), preview(), publish() (+3 more)

### Community 58 - "migrate"
Cohesion: 0.15
Nodes (13): depends_on, condition, db, cap_drop, depends_on, image, networks, profiles (+5 more)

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
Cohesion: 0.17
Nodes (4): public(), register_transport_guard(), test_public_health_only(), test_undeclared_route_denied()

### Community 64 - "db"
Cohesion: 0.17
Nodes (12): environment, image, networks, restart, secrets, security_opt, volumes, POSTGRES_DB (+4 more)

### Community 65 - "cookie"
Cohesion: 0.17
Nodes (10): test_enrollment_dates_capacity_and_concurrent_last_seat(), worker(), ctx(), send(), send(), worker(), cookie(), send() (+2 more)

### Community 66 - "test_production_deployment.py"
Cohesion: 0.29
Nodes (4): test_backup_and_restore_in_private_postgres(), test_compose_resolves_private_db_and_separate_secret_mounts(), test_nginx_host_template_rejects_unsafe_values(), test_production_wsgi_trusts_only_configured_edge()

### Community 68 - "backup"
Cohesion: 0.20
Nodes (10): cap_drop, entrypoint, image, networks, profiles, read_only, secrets, security_opt (+2 more)

### Community 69 - "options"
Cohesion: 0.31
Nodes (10): logging, logging, driver, options, logging, logging, max-file, max-size (+2 more)

### Community 70 - "environment"
Cohesion: 0.24
Nodes (10): DATABASE_URL, PGPASSFILE, SMS_ENV, SMS_MFA_KEY_FILE, SMS_MIGRATION_DATABASE_URL, SMS_PROXY_IP, SMS_SECRET_KEY_FILE, TRUSTED_HOSTS (+2 more)

### Community 71 - "User"
Cohesion: 0.31
Nodes (4): User, test_names_filters_pagination_and_profile_minimization(), test_populated_downgrade_preserves_history(), test_password_hashing_and_normalized_login()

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

### Community 77 - "_actor"
Cohesion: 0.40
Nodes (6): _actor(), account_projection(), _admin_read(), get_account(), get_admin_action(), list_accounts()

### Community 78 - "backup_db.sh"
Cohesion: 0.47
Nodes (4): fail(), PGCONNECT_TIMEOUT, private(), backup_db.sh script

### Community 79 - "publish_term"
Cohesion: 0.67
Nodes (3): publish_term(), post(), token()

### Community 80 - "test_backend.sh"
Cohesion: 0.50
Nodes (3): PYTHONDONTWRITEBYTECODE, test_backend.sh script, SMS_TEST_PG_BIN

## Knowledge Gaps
- **3 isolated node(s):** `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 487 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `command` connect `cli.py` to `migrate`?**
  _High betweenness centrality (0.115) - this node is a cross-community bridge._
- **What connects `PGCONNECT_TIMEOUT`, `PYTHONDONTWRITEBYTECODE`, `SMS_TEST_PG_BIN` to the rest of the system?**
  _3 weakly-connected nodes found - possible missing edges._
- **Should `test_csv_import.py` be split into smaller, more focused modules?**
  _Cohesion score 0.059720869847452125 - nodes in this community are weakly interconnected._
- **Why does `migrate` connect `migrate` to `docker-compose.yml`, `options`, `cli.py`, `environment`?**
  _High betweenness centrality (0.115) - this node is a cross-community bridge._
- **Should `role_required` be split into smaller, more focused modules?**
  _Cohesion score 0.07226107226107226 - nodes in this community are weakly interconnected._
- **Why does `services` connect `docker-compose.yml` to `db`, `backup`, `nginx`, `migrate`, `web`?**
  _High betweenness centrality (0.103) - this node is a cross-community bridge._
- **Should `admin_academic.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1273469387755102 - nodes in this community are weakly interconnected._