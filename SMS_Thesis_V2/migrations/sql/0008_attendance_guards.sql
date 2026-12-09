-- Keep originals intact: applied correction requests are immutable overlays.
CREATE OR REPLACE FUNCTION sms_attendance_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
DECLARE occurrence attendance_sessions; slot timetable_slots; assignment teaching_assignments;
        placement enrollments; term_row terms; policy grading_policies; editable boolean := false;
BEGIN
  IF TG_TABLE_NAME='attendance_sessions' THEN
    occurrence := NEW;
  ELSE
    SELECT * INTO STRICT occurrence FROM attendance_sessions WHERE id=NEW.attendance_session_id;
    IF TG_OP='UPDATE' AND (NEW.attendance_session_id,NEW.enrollment_id) IS DISTINCT FROM (OLD.attendance_session_id,OLD.enrollment_id) THEN
      RAISE EXCEPTION 'Attendance mark identity is immutable' USING ERRCODE='23514';
    END IF;
  END IF;
  SELECT * INTO STRICT slot FROM timetable_slots WHERE id=occurrence.timetable_slot_id;
  SELECT * INTO STRICT assignment FROM teaching_assignments WHERE id=slot.teaching_assignment_id;
  SELECT t.* INTO STRICT term_row FROM terms t JOIN class_sections c ON c.term_id=t.id WHERE c.id=assignment.class_section_id;
  IF TG_TABLE_NAME='attendance_sessions' AND TG_OP='INSERT' THEN
    NEW.grading_policy_id := coalesce(NEW.grading_policy_id,term_row.grading_policy_id);
    occurrence := NEW;
  END IF;
  IF occurrence.grading_policy_id IS NOT NULL THEN
    SELECT * INTO STRICT policy FROM grading_policies WHERE id=occurrence.grading_policy_id;
    IF policy.status<>'frozen' OR policy.term_id<>term_row.id OR term_row.grading_policy_id IS DISTINCT FROM policy.id THEN
      RAISE EXCEPTION 'Attendance requires the selected frozen term policy' USING ERRCODE='23514';
    END IF;
    IF jsonb_typeof(policy.attendance_rules->'edit_window_hours')='number'
       AND (policy.attendance_rules->>'edit_window_hours') ~ '^[0-9]+$' THEN
      editable := (policy.attendance_rules->>'edit_window_hours')::numeric BETWEEN 1 AND 8760
        AND current_timestamp < occurrence.scheduled_end_at + make_interval(hours => (policy.attendance_rules->>'edit_window_hours')::int);
    END IF;
  END IF;
  IF TG_TABLE_NAME='attendance_sessions' AND TG_OP='UPDATE' THEN
    IF OLD.status IN ('locked','cancelled') OR
       (NEW.timetable_slot_id,NEW.local_date,NEW.scheduled_end_at,NEW.grading_policy_id) IS DISTINCT FROM
       (OLD.timetable_slot_id,OLD.local_date,OLD.scheduled_end_at,OLD.grading_policy_id) THEN
      RAISE EXCEPTION 'Attendance history requires a correction revision' USING ERRCODE='23514';
    END IF;
    IF OLD.status='submitted' AND NOT (NEW.status='locked' OR (NEW.status='submitted' AND editable)) THEN
      RAISE EXCEPTION 'Submitted attendance is outside its edit window' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='attendance_records' THEN
    IF occurrence.status<>'draft' AND NOT (occurrence.status='submitted' AND editable AND NEW.status<>'unmarked') THEN
      RAISE EXCEPTION 'Only draft attendance or submitted marks inside the edit window can change; use a correction revision' USING ERRCODE='23514';
    END IF;
  END IF;
  IF term_row.status NOT IN ('setup','open') OR slot.status<>'active'
     OR occurrence.local_date<slot.start_date OR occurrence.local_date>=slot.end_exclusive
     OR extract(isodow FROM occurrence.local_date)::int-1<>slot.weekday
     OR occurrence.local_date>(current_timestamp AT TIME ZONE 'Asia/Phnom_Penh')::date
     OR occurrence.scheduled_end_at<>((occurrence.local_date+slot.end_time) AT TIME ZONE 'Asia/Phnom_Penh') THEN
    RAISE EXCEPTION 'Invalid attendance recurrence, date, UTC end or locked term' USING ERRCODE='23514';
  END IF;
  IF TG_TABLE_NAME='attendance_records' THEN
    SELECT * INTO STRICT placement FROM enrollments WHERE id=NEW.enrollment_id;
    IF placement.class_section_id<>assignment.class_section_id OR occurrence.local_date<placement.start_date OR occurrence.local_date>=placement.end_exclusive THEN
      RAISE EXCEPTION 'Attendance requires dated enrollment in the session section' USING ERRCODE='23514';
    END IF;
  ELSIF NEW.status IN ('submitted','locked') THEN
    IF NEW.grading_policy_id IS NULL THEN
      RAISE EXCEPTION 'Legacy attendance has no frozen policy provenance' USING ERRCODE='23514';
    END IF;
    IF NEW.submitted_at IS NULL OR NEW.submitted_by IS NULL OR EXISTS(
      SELECT 1 FROM enrollments e WHERE e.class_section_id=assignment.class_section_id
      AND e.start_date<=NEW.local_date AND e.end_exclusive>NEW.local_date
      AND NOT EXISTS(SELECT 1 FROM attendance_records r WHERE r.attendance_session_id=NEW.id AND r.enrollment_id=e.id AND r.status<>'unmarked')) THEN
      RAISE EXCEPTION 'Submission requires a complete explicitly marked roster' USING ERRCODE='23514';
    END IF;
    IF TG_OP='INSERT' THEN
      RAISE EXCEPTION 'Create draft attendance before submission' USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION sms_attendance_policy_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$ BEGIN
  IF NEW.grading_policy_id IS DISTINCT FROM OLD.grading_policy_id AND EXISTS(
    SELECT 1 FROM attendance_sessions s JOIN timetable_slots t ON t.id=s.timetable_slot_id
    JOIN teaching_assignments a ON a.id=t.teaching_assignment_id
    JOIN class_sections c ON c.id=a.class_section_id WHERE c.term_id=OLD.id AND s.grading_policy_id IS NOT NULL) THEN
    RAISE EXCEPTION 'Collected attendance pins the term policy; reviewed migration required' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER b_attendance_policy BEFORE UPDATE ON terms FOR EACH ROW EXECUTE FUNCTION sms_attendance_policy_guard();

CREATE FUNCTION sms_correction_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
DECLARE mark attendance_records; occurrence attendance_sessions; actual_term terms;
        policy grading_policies; prior correction_requests; before_value jsonb;
BEGIN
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
CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON correction_requests FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write();
CREATE TRIGGER b_correction BEFORE INSERT OR UPDATE ON correction_requests FOR EACH ROW EXECUTE FUNCTION sms_correction_guard();
CREATE TRIGGER z_version BEFORE UPDATE ON correction_requests FOR EACH ROW EXECUTE FUNCTION sms_stamp_version();
CREATE TRIGGER no_delete BEFORE DELETE ON correction_requests FOR EACH ROW EXECUTE FUNCTION sms_preserve_row();
REVOKE ALL ON FUNCTION sms_attendance_guard(),sms_attendance_policy_guard(),sms_correction_guard() FROM PUBLIC,sms_app_user;
GRANT SELECT,INSERT,UPDATE ON correction_requests TO sms_app_user;
GRANT USAGE,SELECT ON SEQUENCE correction_requests_id_seq TO sms_app_user;
