-- Frozen grading, review and score amendment history.
CREATE OR REPLACE FUNCTION sms_score_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE book gradebooks; assignment teaching_assignments; policy grading_policies;
        assessment assessments; offering policy_subjects; placement enrollments; term_row terms;
BEGIN
    IF TG_TABLE_NAME = 'gradebooks' THEN
        book := NEW;
        IF TG_OP = 'UPDATE' AND (NEW.teaching_assignment_id,NEW.grading_policy_id) IS DISTINCT FROM (OLD.teaching_assignment_id,OLD.grading_policy_id) THEN
            RAISE EXCEPTION 'Gradebook scope is immutable' USING ERRCODE = '23514';
        END IF;
        IF TG_OP='INSERT' AND NEW.status<>'draft' THEN
            RAISE EXCEPTION 'Create a draft gradebook first' USING ERRCODE='23514';
        END IF;
        IF TG_OP='UPDATE' AND NOT (
          (OLD.status='draft' AND NEW.status IN ('draft','submitted')) OR
          (OLD.status='submitted' AND NEW.status IN ('submitted','approved','returned')) OR
          (OLD.status='returned' AND NEW.status='draft')) THEN
            RAISE EXCEPTION 'Invalid or immutable gradebook transition' USING ERRCODE='23514';
        END IF;
        IF NEW.status IN ('submitted','approved','returned') AND (NEW.submitted_by IS NULL OR NEW.submitted_at IS NULL) THEN
            RAISE EXCEPTION 'Submission actor and time are required' USING ERRCODE='23514';
        END IF;
        IF NEW.status IN ('approved','returned') AND (NEW.reviewed_at IS NULL OR NOT EXISTS(
          SELECT 1 FROM users WHERE id=NEW.reviewed_by AND role='academic_admin' AND is_active AND deleted_at IS NULL)) THEN
            RAISE EXCEPTION 'Review requires an active academic administrator' USING ERRCODE='23514';
        END IF;
        IF NEW.status='returned' AND (NEW.return_reason IS NULL OR char_length(btrim(NEW.return_reason)) NOT BETWEEN 10 AND 500 OR EXISTS(
          SELECT 1 FROM correction_requests c JOIN student_scores s ON s.id=c.target_score_id
          WHERE s.gradebook_id=NEW.id AND c.status='applied')) THEN
            RAISE EXCEPTION 'Return needs a reason and no applied score amendments' USING ERRCODE='23514';
        END IF;
    ELSE
        SELECT * INTO STRICT book FROM gradebooks WHERE id = NEW.gradebook_id;
        IF book.status <> 'draft' THEN
            RAISE EXCEPTION 'Submitted or approved gradebook is read-only' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (NEW.gradebook_id,NEW.assessment_id,NEW.student_id,NEW.enrollment_id) IS DISTINCT FROM
           (OLD.gradebook_id,OLD.assessment_id,OLD.student_id,OLD.enrollment_id) THEN
            RAISE EXCEPTION 'Score identity is immutable' USING ERRCODE = '23514';
        END IF;
    END IF;
    SELECT * INTO STRICT assignment FROM teaching_assignments WHERE id = book.teaching_assignment_id;
    SELECT * INTO STRICT policy FROM grading_policies WHERE id = book.grading_policy_id;
    SELECT t.* INTO STRICT term_row FROM terms t JOIN class_sections c ON c.term_id = t.id WHERE c.id = assignment.class_section_id;
    IF policy.term_id <> term_row.id OR term_row.status <> 'open' OR policy.status <> 'frozen' OR term_row.grading_policy_id IS DISTINCT FROM policy.id
       OR NOT EXISTS (SELECT 1 FROM policy_subjects WHERE grading_policy_id = policy.id AND curriculum_subject_id = assignment.curriculum_subject_id) THEN
        RAISE EXCEPTION 'Gradebook needs matching open term, selected frozen policy and assignment offering' USING ERRCODE = '23514';
    END IF;
    IF TG_TABLE_NAME = 'gradebooks' THEN
        IF NEW.status IN ('submitted','approved') AND EXISTS (
            SELECT 1 FROM policy_subjects ps JOIN assessments a ON a.policy_subject_id=ps.id
            JOIN enrollments e ON e.class_section_id=assignment.class_section_id
                AND e.start_date <= a.local_date AND e.end_exclusive > a.local_date
            WHERE ps.grading_policy_id=policy.id AND ps.curriculum_subject_id=assignment.curriculum_subject_id
                AND a.local_date >= assignment.start_date AND a.local_date < assignment.end_exclusive
                AND NOT EXISTS (SELECT 1 FROM student_scores s WHERE s.gradebook_id=NEW.id AND s.assessment_id=a.id
                    AND s.student_id=e.student_id AND s.status <> 'missing')) THEN
            RAISE EXCEPTION 'Submission requires complete eligible scores' USING ERRCODE = '23514';
        END IF;
    END IF;
    IF TG_TABLE_NAME = 'student_scores' THEN
        SELECT * INTO STRICT assessment FROM assessments WHERE id = NEW.assessment_id;
        SELECT * INTO STRICT offering FROM policy_subjects WHERE id = assessment.policy_subject_id;
        SELECT * INTO STRICT placement FROM enrollments WHERE id = NEW.enrollment_id;
        IF offering.grading_policy_id <> policy.id OR offering.curriculum_subject_id <> assignment.curriculum_subject_id OR
           placement.student_id <> NEW.student_id OR placement.class_section_id <> assignment.class_section_id OR
           assessment.local_date < placement.start_date OR assessment.local_date >= placement.end_exclusive OR
           assessment.local_date < assignment.start_date OR assessment.local_date >= assignment.end_exclusive OR NEW.score > assessment.max_score OR (NEW.status='recorded' AND assessment.local_date>(current_timestamp AT TIME ZONE 'Asia/Phnom_Penh')::date) THEN
            RAISE EXCEPTION 'Score violates policy, maximum or dated eligibility' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION sms_correction_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
DECLARE mark attendance_records; occurrence attendance_sessions; actual_term terms;
        policy grading_policies; prior correction_requests; before_value jsonb;
BEGIN
  IF NEW.target_table='student_scores' THEN RETURN NEW; END IF;
  IF TG_OP='INSERT' AND NEW.status<>'pending' THEN
    RAISE EXCEPTION 'Corrections must be staged before review' USING ERRCODE='23514';
  END IF;
  IF TG_OP='UPDATE' THEN
    IF OLD.status<>'pending' OR NEW.status NOT IN ('applied','rejected') OR
      (to_jsonb(NEW)-'status'-'reviewer_id'-'reviewed_at'-'updated_at'-'version') IS DISTINCT FROM
      (to_jsonb(OLD)-'status'-'reviewer_id'-'reviewed_at'-'updated_at'-'version') THEN
      RAISE EXCEPTION 'Correction proposal and applied history are immutable' USING ERRCODE='23514';
    END IF;
    IF NEW.reviewer_id IS DISTINCT FROM NEW.initiator_id THEN
      RAISE EXCEPTION 'This correction requires its original accountable reviewer' USING ERRCODE='23514';
    END IF;
  END IF;
  IF NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.initiator_id AND role='academic_admin'
    AND is_active AND deleted_at IS NULL AND auth_version=NEW.initiator_auth_version) THEN
    RAISE EXCEPTION 'Correction creator is no longer authorized' USING ERRCODE='23514';
  END IF;
  IF NEW.status='rejected' THEN RETURN NEW; END IF;
  IF NEW.expires_at<=current_timestamp THEN
    RAISE EXCEPTION 'Correction proposal expired' USING ERRCODE='23514';
  END IF;
  SELECT * INTO STRICT mark FROM attendance_records WHERE id=NEW.target_id;
  SELECT * INTO STRICT occurrence FROM attendance_sessions WHERE id=mark.attendance_session_id;
  SELECT t.* INTO STRICT actual_term FROM terms t JOIN class_sections c ON c.term_id=t.id
    JOIN teaching_assignments a ON a.class_section_id=c.id JOIN timetable_slots s ON s.teaching_assignment_id=a.id
    WHERE s.id=occurrence.timetable_slot_id;
  SELECT * INTO policy FROM grading_policies WHERE id=occurrence.grading_policy_id;
  IF actual_term.id<>NEW.term_id OR actual_term.status<>'open'
    OR occurrence.status NOT IN ('submitted','locked') OR policy.id IS NULL OR policy.status<>'frozen'
    OR policy.term_id<>actual_term.id OR actual_term.grading_policy_id IS DISTINCT FROM policy.id
    OR mark.version<>NEW.expected_record_version OR occurrence.version<>NEW.expected_session_version THEN
    RAISE EXCEPTION 'Correction needs unchanged finalized attendance in an unpublished open term' USING ERRCODE='23514';
  END IF;
  IF occurrence.status='submitted' AND (jsonb_typeof(policy.attendance_rules->'edit_window_hours') IS DISTINCT FROM 'number'
      OR (policy.attendance_rules->>'edit_window_hours') !~ '^[0-9]+$'
      OR (policy.attendance_rules->>'edit_window_hours')::numeric NOT BETWEEN 1 AND 8760
      OR current_timestamp < occurrence.scheduled_end_at + make_interval(hours => (policy.attendance_rules->>'edit_window_hours')::int)) THEN
    RAISE EXCEPTION 'Teacher edit window must close before an administrator amendment' USING ERRCODE='23514';
  END IF;
  SELECT * INTO prior FROM correction_requests WHERE target_id=NEW.target_id AND status='applied' ORDER BY id DESC LIMIT 1;
  IF prior.id IS DISTINCT FROM NEW.previous_correction_id THEN
    RAISE EXCEPTION 'Correction base is stale' USING ERRCODE='23514';
  END IF;
  before_value := CASE WHEN prior.id IS NULL THEN jsonb_build_object('status',mark.status,'remark',mark.remark) ELSE prior.proposed_change END;
  IF NEW.old_data IS DISTINCT FROM before_value OR NEW.proposed_change=before_value
    OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(NEW.proposed_change) key) IS DISTINCT FROM ARRAY['remark','status']
    OR (NEW.proposed_change->>'status') IS NULL OR (NEW.proposed_change->>'status') NOT IN ('present','absent','late','excused')
    OR NOT (NEW.proposed_change->'remark'='null'::jsonb OR
      (jsonb_typeof(NEW.proposed_change->'remark')='string' AND char_length(NEW.proposed_change->>'remark')<=500)) THEN
    RAISE EXCEPTION 'Correction requires a matching base and bounded explicit mark' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION sms_grade_correction_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
DECLARE mark student_scores; book gradebooks; policy grading_policies; term_row terms;
        exam assessments; prior correction_requests; base jsonb; value numeric;
BEGIN
  IF NEW.target_table<>'student_scores' THEN RETURN NEW; END IF;
  IF TG_OP='INSERT' AND NEW.status<>'pending' THEN
    RAISE EXCEPTION 'Score amendments must be staged first' USING ERRCODE='23514';
  END IF;
  IF TG_OP='UPDATE' AND (OLD.status<>'pending' OR NEW.status NOT IN ('applied','rejected') OR
    (to_jsonb(NEW)-'status'-'reviewer_id'-'reviewed_at'-'updated_at'-'version') IS DISTINCT FROM
    (to_jsonb(OLD)-'status'-'reviewer_id'-'reviewed_at'-'updated_at'-'version') OR NEW.reviewer_id IS DISTINCT FROM NEW.initiator_id) THEN
    RAISE EXCEPTION 'Score proposal and applied history are immutable' USING ERRCODE='23514';
  END IF;
  IF NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.initiator_id AND role='academic_admin' AND is_active AND deleted_at IS NULL AND auth_version=NEW.initiator_auth_version) THEN
    RAISE EXCEPTION 'Score amendment creator is no longer authorized' USING ERRCODE='23514';
  END IF;
  IF NEW.status='rejected' THEN RETURN NEW; END IF;
  SELECT * INTO STRICT mark FROM student_scores WHERE id=NEW.target_score_id;
  SELECT * INTO STRICT book FROM gradebooks WHERE id=mark.gradebook_id;
  SELECT * INTO STRICT policy FROM grading_policies WHERE id=book.grading_policy_id;
  SELECT * INTO STRICT term_row FROM terms WHERE id=policy.term_id;
  SELECT * INTO STRICT exam FROM assessments WHERE id=mark.assessment_id;
  IF NEW.expires_at<=current_timestamp OR book.status<>'submitted' OR term_row.status<>'open' OR term_row.id<>NEW.term_id
     OR policy.status<>'frozen' OR term_row.grading_policy_id IS DISTINCT FROM policy.id
     OR mark.version<>NEW.expected_record_version OR book.version<>NEW.expected_gradebook_version THEN
    RAISE EXCEPTION 'Score amendment needs unchanged submitted scores in an open unpublished term' USING ERRCODE='23514';
  END IF;
  SELECT * INTO prior FROM correction_requests WHERE target_score_id=mark.id AND status='applied' ORDER BY id DESC LIMIT 1;
  base:=CASE WHEN prior.id IS NULL THEN jsonb_build_object('status',mark.status,'score',CASE WHEN mark.score IS NULL THEN NULL ELSE mark.score::text END) ELSE prior.proposed_change END;
  IF prior.id IS DISTINCT FROM NEW.previous_correction_id OR NEW.old_data IS DISTINCT FROM base OR NEW.proposed_change=base
    OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(NEW.proposed_change) key) IS DISTINCT FROM ARRAY['score','status']
    OR (NEW.proposed_change->>'status') IS DISTINCT FROM 'recorded'
    OR jsonb_typeof(NEW.proposed_change->'score') IS DISTINCT FROM 'string'
    OR (NEW.proposed_change->>'score') !~ '^[0-9]{1,8}(\.[0-9]{1,4})?$' THEN
    RAISE EXCEPTION 'Score amendment requires exact base and a bounded recorded score' USING ERRCODE='23514';
  END IF;
  value:=(NEW.proposed_change->>'score')::numeric;
  IF value<0 OR value>exam.max_score OR exam.local_date>(current_timestamp AT TIME ZONE 'Asia/Phnom_Penh')::date THEN
    RAISE EXCEPTION 'Amended score exceeds assessment range or date' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER c_grade_correction BEFORE INSERT OR UPDATE ON correction_requests FOR EACH ROW EXECUTE FUNCTION sms_grade_correction_guard();
CREATE FUNCTION sms_grade_policy_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$ BEGIN
  IF NEW.grading_policy_id IS DISTINCT FROM OLD.grading_policy_id AND EXISTS(
    SELECT 1 FROM gradebooks g JOIN grading_policies p ON p.id=g.grading_policy_id WHERE p.term_id=OLD.id) THEN
    RAISE EXCEPTION 'Gradebooks pin their term policy; reviewed recalculation required' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER c_grade_policy BEFORE UPDATE ON terms FOR EACH ROW EXECUTE FUNCTION sms_grade_policy_guard();
REVOKE ALL ON FUNCTION sms_score_guard(),sms_correction_guard(),sms_grade_correction_guard(),sms_grade_policy_guard() FROM PUBLIC,sms_app_user;
