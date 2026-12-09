-- Initial publication only. Future republication requires a reviewed migration.
CREATE FUNCTION sms_publication_guard() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,public AS $$
DECLARE t terms;
BEGIN
 SELECT * INTO STRICT t FROM terms WHERE id=NEW.term_id;
 IF t.status<>'open' OR t.program_type<>'k12_khmer' OR t.current_publication_id IS NOT NULL OR
    (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Phnom_Penh')::date < t.end_exclusive OR
    NOT EXISTS(SELECT 1 FROM grading_policies WHERE id=t.grading_policy_id AND status='frozen' AND is_demo) THEN
   RAISE EXCEPTION 'Publication requires an ended open K12 term and frozen demonstration policy' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.creator_id AND role='academic_admin' AND is_active AND deleted_at IS NULL AND auth_version=NEW.creator_auth_version) THEN
   RAISE EXCEPTION 'Publication creator is no longer authorized' USING ERRCODE='23514';
 END IF;
 IF TG_OP='INSERT' THEN
   IF NEW.status<>'staged' THEN RAISE EXCEPTION 'Stage and review publication first' USING ERRCODE='23514'; END IF;
 ELSE
   IF OLD.status<>'staged' OR NEW.status<>'published' OR NEW.expires_at<=CURRENT_TIMESTAMP OR
      (to_jsonb(NEW)-'status'-'approved_by'-'published_at'-'updated_at'-'version') IS DISTINCT FROM
      (to_jsonb(OLD)-'status'-'approved_by'-'published_at'-'updated_at'-'version') OR t.version<>NEW.expected_term_version THEN
     RAISE EXCEPTION 'Publication is immutable, stale or expired' USING ERRCODE='23514';
   END IF;
   IF NEW.student_count<>(SELECT count(*) FROM term_results WHERE publication_id=NEW.id) OR
      NEW.student_count<>(SELECT count(*) FROM enrollments e JOIN class_sections c ON c.id=e.class_section_id
        WHERE c.term_id=t.id AND e.start_date<=t.end_exclusive-1 AND e.end_exclusive>t.end_exclusive-1) OR
      EXISTS(SELECT 1 FROM term_results r WHERE r.publication_id=NEW.id AND
        (SELECT count(*) FROM term_result_subjects rs WHERE rs.term_result_id=r.id)<>
        (SELECT count(*) FROM policy_subjects ps JOIN curriculum_subjects cs ON cs.id=ps.curriculum_subject_id
         JOIN class_sections c ON c.curriculum_id=cs.curriculum_id WHERE c.id=r.cohort_section_id AND ps.grading_policy_id=t.grading_policy_id)) THEN
     RAISE EXCEPTION 'Publication requires the complete cohort and subjects' USING ERRCODE='23514';
   END IF;
   IF EXISTS(SELECT 1 FROM gradebooks b JOIN teaching_assignments a ON a.id=b.teaching_assignment_id
      JOIN class_sections c ON c.id=a.class_section_id WHERE c.term_id=t.id AND b.status<>'approved') OR
      EXISTS(SELECT 1 FROM term_results r JOIN class_sections c ON c.id=r.cohort_section_id
       JOIN curriculum_subjects cs ON cs.curriculum_id=c.curriculum_id
       JOIN policy_subjects ps ON ps.curriculum_subject_id=cs.id AND ps.grading_policy_id=t.grading_policy_id
       JOIN assessments e ON e.policy_subject_id=ps.id WHERE r.publication_id=NEW.id AND NOT EXISTS(
        SELECT 1 FROM student_scores s JOIN gradebooks b ON b.id=s.gradebook_id
        WHERE s.student_id=r.student_id AND s.assessment_id=e.id AND b.status='approved'
        AND b.grading_policy_id=t.grading_policy_id
        AND coalesce((SELECT q.proposed_change->>'status' FROM correction_requests q
          WHERE q.target_score_id=s.id AND q.status='applied' ORDER BY q.id DESC LIMIT 1),s.status)='recorded')) THEN
     RAISE EXCEPTION 'Publication requires all approved resolved scores' USING ERRCODE='23514';
   END IF;
   IF EXISTS(SELECT 1 FROM term_results r JOIN enrollments e ON e.student_id=r.student_id
      JOIN class_sections c ON c.id=e.class_section_id AND c.term_id=t.id
      JOIN teaching_assignments a ON a.class_section_id=c.id
      JOIN timetable_slots s ON s.teaching_assignment_id=a.id AND s.status='active'
      CROSS JOIN LATERAL generate_series(greatest(e.start_date,a.start_date,s.start_date)::timestamp,
       (least(e.end_exclusive,a.end_exclusive,s.end_exclusive)-1)::timestamp,interval '1 day') AS day(d)
      LEFT JOIN attendance_sessions occurrence ON occurrence.timetable_slot_id=s.id AND occurrence.local_date=day.d::date
      LEFT JOIN attendance_records mark ON mark.attendance_session_id=occurrence.id AND mark.enrollment_id=e.id
      WHERE r.publication_id=NEW.id AND extract(isodow FROM day.d)::int-1=s.weekday
      AND (occurrence.id IS NULL OR occurrence.status='draft' OR (occurrence.status<>'cancelled' AND
        (occurrence.grading_policy_id IS DISTINCT FROM t.grading_policy_id OR mark.id IS NULL OR mark.status='unmarked')))) THEN
     RAISE EXCEPTION 'Publication requires complete scheduled attendance' USING ERRCODE='23514';
   END IF;
 END IF;
 RETURN NEW;
END $$;

CREATE FUNCTION sms_result_guard() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,public AS $$
DECLARE p result_publications; r term_results;
BEGIN
 IF TG_TABLE_NAME='term_results' THEN
   SELECT * INTO STRICT p FROM result_publications WHERE id=NEW.publication_id;
   IF NEW.term_id<>p.term_id OR NOT EXISTS(SELECT 1 FROM terms t JOIN class_sections c ON c.term_id=t.id
      JOIN enrollments e ON e.class_section_id=c.id WHERE t.id=p.term_id AND c.id=NEW.cohort_section_id
      AND t.grading_policy_id=NEW.grading_policy_id AND e.student_id=NEW.student_id
      AND e.start_date<=t.end_exclusive-1 AND e.end_exclusive>t.end_exclusive-1) THEN
     RAISE EXCEPTION 'Result cohort or policy mismatch' USING ERRCODE='23514';
   END IF;
 ELSE
   SELECT * INTO STRICT r FROM term_results WHERE id=NEW.term_result_id;
   SELECT * INTO STRICT p FROM result_publications WHERE id=r.publication_id;
   IF NOT EXISTS(SELECT 1 FROM policy_subjects ps JOIN curriculum_subjects cs ON cs.id=ps.curriculum_subject_id
      JOIN class_sections c ON c.curriculum_id=cs.curriculum_id WHERE c.id=r.cohort_section_id
      AND ps.grading_policy_id=r.grading_policy_id AND cs.id=NEW.curriculum_subject_id AND ps.coefficient=NEW.coefficient) THEN
     RAISE EXCEPTION 'Result subject or coefficient mismatch' USING ERRCODE='23514';
   END IF;
 END IF;
 IF p.status<>'staged' THEN RAISE EXCEPTION 'Published snapshots cannot be extended' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;

CREATE FUNCTION sms_publication_pointer() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,public AS $$
BEGIN
 IF NEW.current_publication_id IS NOT NULL AND
   (NEW.status<>'locked' OR NOT EXISTS(SELECT 1 FROM result_publications p WHERE p.id=NEW.current_publication_id
       AND p.term_id=NEW.id AND p.status='published' AND p.revision=1)) THEN
   RAISE EXCEPTION 'Current pointer requires matching complete locked publication' USING ERRCODE='23514';
 END IF;
 IF TG_OP='UPDATE' AND OLD.current_publication_id IS NOT NULL AND NEW.current_publication_id IS DISTINCT FROM OLD.current_publication_id THEN
   RAISE EXCEPTION 'Published pointer requires reviewed republication' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;

CREATE FUNCTION sms_publication_commit() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,public AS $$
BEGIN
 IF TG_TABLE_NAME='result_publications' AND NEW.status='published' AND
    NOT EXISTS(SELECT 1 FROM terms WHERE id=NEW.term_id AND current_publication_id=NEW.id AND status='locked') THEN
   RAISE EXCEPTION 'Publication and current pointer must commit together' USING ERRCODE='23514';
 END IF;
 RETURN NULL;
END $$;

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['result_publications','term_results','term_result_subjects'] LOOP
   EXECUTE format('CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON %I FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write()',t);
   EXECUTE format('CREATE TRIGGER no_delete BEFORE DELETE ON %I FOR EACH ROW EXECUTE FUNCTION sms_preserve_row()',t);
   EXECUTE format('REVOKE ALL ON %I FROM PUBLIC,sms_app_user',t);
   EXECUTE format('GRANT SELECT,INSERT ON %I TO sms_app_user',t);
   EXECUTE format('GRANT USAGE,SELECT ON SEQUENCE %I TO sms_app_user',t||'_id_seq');
 END LOOP;
END $$;
GRANT UPDATE ON result_publications TO sms_app_user;
CREATE TRIGGER b_publication BEFORE INSERT OR UPDATE ON result_publications FOR EACH ROW EXECUTE FUNCTION sms_publication_guard();
CREATE TRIGGER z_version BEFORE UPDATE ON result_publications FOR EACH ROW EXECUTE FUNCTION sms_stamp_version();
CREATE TRIGGER b_result BEFORE INSERT ON term_results FOR EACH ROW EXECUTE FUNCTION sms_result_guard();
CREATE TRIGGER b_result BEFORE INSERT ON term_result_subjects FOR EACH ROW EXECUTE FUNCTION sms_result_guard();
CREATE TRIGGER immutable_result BEFORE UPDATE ON term_results FOR EACH ROW EXECUTE FUNCTION sms_preserve_row();
CREATE TRIGGER immutable_result BEFORE UPDATE ON term_result_subjects FOR EACH ROW EXECUTE FUNCTION sms_preserve_row();
CREATE TRIGGER c_publication_pointer BEFORE INSERT OR UPDATE ON terms FOR EACH ROW EXECUTE FUNCTION sms_publication_pointer();
CREATE CONSTRAINT TRIGGER publication_commit AFTER INSERT OR UPDATE ON result_publications DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION sms_publication_commit();
REVOKE ALL ON FUNCTION sms_publication_guard(),sms_result_guard(),sms_publication_pointer(),sms_publication_commit() FROM PUBLIC,sms_app_user;
