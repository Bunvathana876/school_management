-- Versioned slot edits preserve every held occurrence and all attendance references.
CREATE OR REPLACE FUNCTION sms_slot_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
DECLARE assignment teaching_assignments; term_row terms; prior timetable_slots;
        business_today date := (current_timestamp AT TIME ZONE 'Asia/Phnom_Penh')::date;
BEGIN
  SELECT * INTO STRICT assignment FROM teaching_assignments WHERE id=NEW.teaching_assignment_id;
  SELECT t.* INTO STRICT term_row FROM terms t JOIN class_sections c ON c.term_id=t.id WHERE c.id=assignment.class_section_id;
  IF term_row.status NOT IN ('setup','open') OR assignment.status<>'active'
     OR NEW.start_date<assignment.start_date OR NEW.end_exclusive>assignment.end_exclusive THEN
    RAISE EXCEPTION 'Slot must be inside editable assignment dates' USING ERRCODE='23514';
  END IF;
  IF NOT EXISTS(SELECT 1 FROM classrooms r JOIN class_sections c ON c.id=assignment.class_section_id
      JOIN academic_years y ON y.id=term_row.academic_year_id
      WHERE r.id=NEW.classroom_id AND r.is_active AND r.deleted_at IS NULL AND r.capacity>=c.max_students
      AND c.status='active' AND y.status IN ('setup','open')) THEN
    RAISE EXCEPTION 'Slot needs editable section/year and a sufficiently large active room' USING ERRCODE='23514';
  END IF;
  IF TG_OP='UPDATE' THEN
    IF OLD.status='retired' OR (NEW.teaching_assignment_id,NEW.classroom_id,NEW.weekday,NEW.start_time,NEW.end_time,NEW.start_date,NEW.replaces_slot_id)
       IS DISTINCT FROM (OLD.teaching_assignment_id,OLD.classroom_id,OLD.weekday,OLD.start_time,OLD.end_time,OLD.start_date,OLD.replaces_slot_id) THEN
      RAISE EXCEPTION 'Create a new slot instead of rewriting recurrence history' USING ERRCODE='23514';
    END IF;
    IF NEW.end_exclusive IS DISTINCT FROM OLD.end_exclusive AND
       (NEW.end_exclusive>=OLD.end_exclusive OR NEW.end_exclusive<=business_today OR NEW.status<>'active'
        OR EXISTS(SELECT 1 FROM attendance_sessions WHERE timetable_slot_id=OLD.id AND local_date>=NEW.end_exclusive)) THEN
      RAISE EXCEPTION 'Slot ending cannot remove historical or recorded occurrences' USING ERRCODE='23514';
    END IF;
    IF NEW.status='retired' AND (OLD.start_date<=business_today OR NEW.end_exclusive<>OLD.end_exclusive
       OR EXISTS(SELECT 1 FROM attendance_sessions WHERE timetable_slot_id=OLD.id)) THEN
      RAISE EXCEPTION 'Only an unused future slot can be retired entirely' USING ERRCODE='23514';
    END IF;
  ELSE
    IF NEW.status<>'active' THEN
      RAISE EXCEPTION 'New slot must start active' USING ERRCODE='23514';
    END IF;
    IF NEW.replaces_slot_id IS NOT NULL THEN
      SELECT * INTO STRICT prior FROM timetable_slots WHERE id=NEW.replaces_slot_id;
      IF prior.teaching_assignment_id<>NEW.teaching_assignment_id OR NEW.start_date<=business_today OR
         NOT ((prior.status='active' AND prior.end_exclusive=NEW.start_date) OR
              (prior.status='retired' AND prior.start_date=NEW.start_date)) THEN
        RAISE EXCEPTION 'Replacement must continue the same dated assignment after the old slot closes' USING ERRCODE='23514';
      END IF;
    END IF;
  END IF;
  IF NEW.status='active' AND EXISTS(
    SELECT 1 FROM timetable_slots s JOIN teaching_assignments a ON a.id=s.teaching_assignment_id
    WHERE s.id<>NEW.id AND s.status='active' AND s.weekday=NEW.weekday
      AND s.start_time<NEW.end_time AND NEW.start_time<s.end_time
      AND (a.teacher_id=assignment.teacher_id OR a.class_section_id=assignment.class_section_id OR s.classroom_id=NEW.classroom_id)
      AND greatest(s.start_date,NEW.start_date)+((NEW.weekday-(extract(isodow FROM greatest(s.start_date,NEW.start_date))::int-1)+7)%7)
          <least(s.end_exclusive,NEW.end_exclusive)
  ) THEN
    RAISE EXCEPTION 'Recurring teacher, room or section conflict' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION sms_assignment_eligibility_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$ BEGIN
  IF NOT EXISTS(SELECT 1 FROM teacher_profiles p LEFT JOIN users u ON u.id=p.user_id
    WHERE p.id=NEW.teacher_id AND p.is_active AND p.deleted_at IS NULL
    AND (p.user_id IS NULL OR (u.is_active AND u.deleted_at IS NULL AND u.role='teacher'))) OR
    NOT EXISTS(SELECT 1 FROM curriculum_subjects cs JOIN subjects s ON s.id=cs.subject_id
      JOIN curricula c ON c.id=cs.curriculum_id JOIN grade_levels g ON g.id=c.grade_level_id
      WHERE cs.id=NEW.curriculum_subject_id AND s.is_active AND s.deleted_at IS NULL
      AND c.is_active AND c.deleted_at IS NULL AND g.is_active AND g.deleted_at IS NULL) THEN
    RAISE EXCEPTION 'Assignment needs eligible teacher and curriculum subject' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER b_schedule_assignment BEFORE INSERT OR UPDATE ON teaching_assignments FOR EACH ROW EXECUTE FUNCTION sms_assignment_eligibility_guard();

CREATE FUNCTION sms_retired_attendance_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$ BEGIN
  IF NOT EXISTS(SELECT 1 FROM timetable_slots WHERE id=NEW.timetable_slot_id AND status='active') THEN
    RAISE EXCEPTION 'Retired future slots cannot acquire attendance' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER b_schedule_attendance BEFORE INSERT OR UPDATE ON attendance_sessions FOR EACH ROW EXECUTE FUNCTION sms_retired_attendance_guard();
REVOKE ALL ON FUNCTION sms_slot_guard(),sms_assignment_eligibility_guard(),sms_retired_attendance_guard() FROM PUBLIC,sms_app_user;
