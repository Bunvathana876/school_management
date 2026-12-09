-- Frozen revision 0010 schema; generated once from the reviewed model contract.

CREATE TABLE result_publications (
	term_id BIGINT NOT NULL, 
	revision INTEGER DEFAULT '1' NOT NULL, 
	previous_publication_id BIGINT, 
	status VARCHAR(16) DEFAULT 'staged' NOT NULL, 
	creator_id BIGINT NOT NULL, 
	creator_auth_version INTEGER NOT NULL, 
	approved_by BIGINT, 
	published_at TIMESTAMP WITH TIME ZONE, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	idempotency_key VARCHAR(36) NOT NULL, 
	source_digest VARCHAR(64) NOT NULL, 
	expected_term_version INTEGER NOT NULL, 
	student_count INTEGER NOT NULL, 
	context_snapshot JSONB NOT NULL, 
	reason VARCHAR(500) NOT NULL, 
	id BIGINT GENERATED ALWAYS AS IDENTITY, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	version INTEGER DEFAULT '1' NOT NULL, 
	CONSTRAINT pk_result_publications PRIMARY KEY (id), 
	CONSTRAINT ck_result_publications_status_allowed CHECK (status IN ('staged', 'published')), 
	CONSTRAINT ck_result_publications_initial_revision_only CHECK (revision = 1 AND previous_publication_id IS NULL), 
	CONSTRAINT ck_result_publications_bounds CHECK (student_count BETWEEN 1 AND 500 AND creator_auth_version > 0 AND expected_term_version > 0), 
	CONSTRAINT ck_result_publications_review_metadata CHECK (source_digest ~ '^[a-f0-9]{64}$' AND char_length(btrim(reason)) BETWEEN 10 AND 500), 
	CONSTRAINT ck_result_publications_expiry CHECK (expires_at > created_at AND expires_at <= created_at + interval '15 minutes'), 
	CONSTRAINT ck_result_publications_state CHECK ((status='staged' AND approved_by IS NULL AND published_at IS NULL) OR (status='published' AND approved_by=creator_id AND published_at IS NOT NULL AND published_at >= created_at)), 
	CONSTRAINT ck_result_publications_context_bound CHECK (jsonb_typeof(context_snapshot)='object' AND octet_length(context_snapshot::text)<=32768), 
	CONSTRAINT fk_result_publications_term_id_terms FOREIGN KEY(term_id) REFERENCES terms (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_result_publications_previous_publication_id_result_p_40b3 FOREIGN KEY(previous_publication_id) REFERENCES result_publications (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_result_publications_creator_id_users FOREIGN KEY(creator_id) REFERENCES users (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_result_publications_approved_by_users FOREIGN KEY(approved_by) REFERENCES users (id) ON DELETE RESTRICT, 
	CONSTRAINT uq_result_publications_idempotency_key UNIQUE (idempotency_key)
)

;
CREATE INDEX ix_result_publications_approved_by ON result_publications (approved_by);
CREATE INDEX ix_result_publications_creator_id ON result_publications (creator_id);
CREATE INDEX ix_result_publications_previous_publication_id ON result_publications (previous_publication_id);
CREATE INDEX ix_result_publications_term_id ON result_publications (term_id);
CREATE UNIQUE INDEX uq_publication_published_revision ON result_publications (term_id, revision) WHERE status='published';

CREATE TABLE term_results (
	publication_id BIGINT NOT NULL, 
	student_id BIGINT NOT NULL, 
	term_id BIGINT NOT NULL, 
	grading_policy_id BIGINT NOT NULL, 
	cohort_section_id BIGINT NOT NULL, 
	average NUMERIC(5, 2) NOT NULL, 
	letter_grade VARCHAR(1) NOT NULL, 
	passed BOOLEAN NOT NULL, 
	rank INTEGER NOT NULL, 
	cohort_size INTEGER NOT NULL, 
	identity_snapshot JSONB NOT NULL, 
	attendance_snapshot JSONB NOT NULL, 
	remarks VARCHAR(500) DEFAULT '' NOT NULL, 
	id BIGINT GENERATED ALWAYS AS IDENTITY, 
	CONSTRAINT pk_term_results PRIMARY KEY (id), 
	CONSTRAINT uq_term_results_publication_id UNIQUE (publication_id, student_id), 
	CONSTRAINT ck_term_results_result_bounds CHECK (average BETWEEN 0 AND 100 AND rank BETWEEN 1 AND cohort_size AND cohort_size BETWEEN 1 AND 500), 
	CONSTRAINT ck_term_results_letter_grade_allowed CHECK (letter_grade IN ('A', 'B', 'C', 'D', 'E', 'F')), 
	CONSTRAINT ck_term_results_snapshot_bounds CHECK (jsonb_typeof(identity_snapshot)='object' AND octet_length(identity_snapshot::text)<=8192 AND jsonb_typeof(attendance_snapshot)='object' AND octet_length(attendance_snapshot::text)<=131072), 
	CONSTRAINT fk_term_results_publication_id_result_publications FOREIGN KEY(publication_id) REFERENCES result_publications (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_term_results_student_id_student_profiles FOREIGN KEY(student_id) REFERENCES student_profiles (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_term_results_term_id_terms FOREIGN KEY(term_id) REFERENCES terms (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_term_results_grading_policy_id_grading_policies FOREIGN KEY(grading_policy_id) REFERENCES grading_policies (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_term_results_cohort_section_id_class_sections FOREIGN KEY(cohort_section_id) REFERENCES class_sections (id) ON DELETE RESTRICT
)

;
CREATE INDEX ix_term_results_cohort_section_id ON term_results (cohort_section_id);
CREATE INDEX ix_term_results_grading_policy_id ON term_results (grading_policy_id);
CREATE INDEX ix_term_results_publication_id ON term_results (publication_id);
CREATE INDEX ix_term_results_student_id ON term_results (student_id);
CREATE INDEX ix_term_results_term_id ON term_results (term_id);

CREATE TABLE term_result_subjects (
	term_result_id BIGINT NOT NULL, 
	curriculum_subject_id BIGINT NOT NULL, 
	name_kh VARCHAR(150) NOT NULL, 
	name_en VARCHAR(150) NOT NULL, 
	coefficient NUMERIC(12, 4) NOT NULL, 
	average NUMERIC(24, 20) NOT NULL, 
	assessment_snapshot JSONB NOT NULL, 
	id BIGINT GENERATED ALWAYS AS IDENTITY, 
	CONSTRAINT pk_term_result_subjects PRIMARY KEY (id), 
	CONSTRAINT uq_term_result_subjects_term_result_id UNIQUE (term_result_id, curriculum_subject_id), 
	CONSTRAINT ck_term_result_subjects_numeric_bounds CHECK (average BETWEEN 0 AND 100 AND coefficient > 0 AND coefficient < 'Infinity'::numeric), 
	CONSTRAINT ck_term_result_subjects_assessment_bounds CHECK (jsonb_typeof(assessment_snapshot)='array' AND jsonb_array_length(assessment_snapshot) BETWEEN 1 AND 100 AND octet_length(assessment_snapshot::text)<=65536), 
	CONSTRAINT fk_term_result_subjects_term_result_id_term_results FOREIGN KEY(term_result_id) REFERENCES term_results (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_term_result_subjects_curriculum_subject_id_curriculu_1d60 FOREIGN KEY(curriculum_subject_id) REFERENCES curriculum_subjects (id) ON DELETE RESTRICT
)

;
CREATE INDEX ix_term_result_subjects_curriculum_subject_id ON term_result_subjects (curriculum_subject_id);
CREATE INDEX ix_term_result_subjects_term_result_id ON term_result_subjects (term_result_id);
