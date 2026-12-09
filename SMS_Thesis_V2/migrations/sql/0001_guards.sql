-- Immutable revision asset. All SQL runs as sms_owner in the migration transaction.
-- Stage 2 serializes writes before row locks. This deliberately conservative
-- single-school lock prevents phantom/capacity races until scoped services exist.
CREATE FUNCTION sms_serialize_write() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'Stage 2 writes require READ COMMITTED for locked rechecks' USING ERRCODE = '23514';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended('sms:domain-write', 0));
    RETURN NULL;
END $$;

CREATE FUNCTION sms_preserve_row() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    RAISE EXCEPTION 'Historical rows cannot be deleted or rewritten' USING ERRCODE = '23514';
END $$;

CREATE FUNCTION sms_stamp_version() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'Creation timestamp is immutable' USING ERRCODE = '23514';
    END IF;
    NEW.updated_at := clock_timestamp();
    NEW.version := OLD.version + 1;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_identity_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE expected_role text;
BEGIN
    IF TG_TABLE_NAME = 'users' THEN
        IF TG_OP = 'UPDATE' THEN
            IF NEW.user_code <> OLD.user_code OR NEW.login_normalized <> OLD.login_normalized THEN
                RAISE EXCEPTION 'Bootstrap identity is immutable; account recovery requires its own workflow' USING ERRCODE = '23514';
            END IF;
            IF OLD.role = 'super_admin' AND OLD.is_active AND
               (NEW.role <> 'super_admin' OR NOT NEW.is_active) AND
               NOT EXISTS (SELECT 1 FROM users WHERE role = 'super_admin' AND is_active AND id <> OLD.id) THEN
                RAISE EXCEPTION 'Last active super admin must survive' USING ERRCODE = '23514';
            END IF;
            IF (NEW.role <> 'student' AND EXISTS (SELECT 1 FROM student_profiles WHERE user_id = NEW.id))
               OR (NEW.role <> 'teacher' AND EXISTS (SELECT 1 FROM teacher_profiles WHERE user_id = NEW.id))
               OR (NEW.role <> 'parent' AND EXISTS (SELECT 1 FROM guardian_profiles WHERE user_id = NEW.id)) THEN
                RAISE EXCEPTION 'Role conflicts with linked school profile' USING ERRCODE = '23514';
            END IF;
            IF (NEW.role, NEW.is_active, NEW.password_hash, NEW.deleted_at) IS DISTINCT FROM
               (OLD.role, OLD.is_active, OLD.password_hash, OLD.deleted_at) THEN
                NEW.auth_version := OLD.auth_version + 1;
            ELSIF NEW.auth_version < OLD.auth_version THEN
                RAISE EXCEPTION 'Authentication version cannot decrease' USING ERRCODE = '23514';
            END IF;
        END IF;
    ELSE
        IF TG_OP = 'UPDATE' AND (to_jsonb(NEW)->>(CASE TG_TABLE_NAME WHEN 'student_profiles' THEN 'student_code' WHEN 'teacher_profiles' THEN 'teacher_code' ELSE 'guardian_code' END)) IS DISTINCT FROM
           (to_jsonb(OLD)->>(CASE TG_TABLE_NAME WHEN 'student_profiles' THEN 'student_code' WHEN 'teacher_profiles' THEN 'teacher_code' ELSE 'guardian_code' END)) THEN
            RAISE EXCEPTION 'School profile codes are immutable' USING ERRCODE = '23514';
        END IF;
        expected_role := CASE TG_TABLE_NAME WHEN 'student_profiles' THEN 'student' WHEN 'teacher_profiles' THEN 'teacher' ELSE 'parent' END;
        IF NEW.user_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM users WHERE id = NEW.user_id AND role = expected_role) THEN
            RAISE EXCEPTION 'Account role does not match school profile' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_guardian_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND (OLD.status = 'revoked' OR
       (NEW.guardian_id, NEW.student_id) IS DISTINCT FROM (OLD.guardian_id, OLD.student_id)) THEN
        RAISE EXCEPTION 'Guardian link history is immutable' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status = 'active' AND (NEW.status = 'pending' OR
       (NEW.verified_by,NEW.verified_at,NEW.verification_reference) IS DISTINCT FROM (OLD.verified_by,OLD.verified_at,OLD.verification_reference)) THEN
        RAISE EXCEPTION 'Verified authority can only be preserved or revoked' USING ERRCODE = '23514';
    END IF;
    IF NEW.status = 'active' AND (
        NOT EXISTS (SELECT 1 FROM guardian_profiles WHERE id = NEW.guardian_id AND is_active) OR
        NOT EXISTS (SELECT 1 FROM student_profiles WHERE id = NEW.student_id AND is_active) OR
        NOT EXISTS (SELECT 1 FROM users WHERE id = NEW.verified_by AND role = 'academic_admin' AND is_active)) THEN
        RAISE EXCEPTION 'Active authority needs eligible profiles and academic verification' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_structure_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE year_row academic_years; term_row terms; section_row class_sections; offering curriculum_subjects;
BEGIN
    IF TG_TABLE_NAME = 'academic_years' THEN
        IF TG_OP = 'UPDATE' AND (NEW.code, NEW.start_date, NEW.end_exclusive) IS DISTINCT FROM (OLD.code, OLD.start_date, OLD.end_exclusive) THEN
            RAISE EXCEPTION 'Year identity and boundaries are immutable' USING ERRCODE = '23514';
        END IF;
    ELSIF TG_TABLE_NAME = 'terms' THEN
        SELECT * INTO STRICT year_row FROM academic_years WHERE id = NEW.academic_year_id;
        IF NEW.start_date < year_row.start_date OR NEW.end_exclusive > year_row.end_exclusive THEN
            RAISE EXCEPTION 'Term must be contained in its year' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (NEW.academic_year_id, NEW.code, NEW.program_type, NEW.start_date, NEW.end_exclusive) IS DISTINCT FROM
           (OLD.academic_year_id, OLD.code, OLD.program_type, OLD.start_date, OLD.end_exclusive) THEN
            RAISE EXCEPTION 'Term identity and boundaries are immutable' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND OLD.status IN ('published','locked','archived') AND NEW IS DISTINCT FROM OLD THEN
            RAISE EXCEPTION 'Locked term needs a reviewed correction workflow' USING ERRCODE = '23514';
        END IF;
        IF NEW.grading_policy_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM grading_policies WHERE id = NEW.grading_policy_id AND term_id = NEW.id AND status = 'frozen') THEN
            RAISE EXCEPTION 'Selected policy must be frozen and belong to this term' USING ERRCODE = '23514';
        END IF;
    ELSIF TG_TABLE_NAME = 'curricula' THEN
        IF TG_OP = 'UPDATE' AND (NEW.grade_level_id, NEW.stream, NEW.curriculum_version, NEW.effective_date) IS DISTINCT FROM
           (OLD.grade_level_id, OLD.stream, OLD.curriculum_version, OLD.effective_date) THEN
            RAISE EXCEPTION 'Create a new curriculum version instead' USING ERRCODE = '23514';
        END IF;
    ELSIF TG_TABLE_NAME = 'curriculum_subjects' THEN
        IF TG_OP = 'UPDATE' AND (NEW.curriculum_id, NEW.subject_id, NEW.is_required) IS DISTINCT FROM
           (OLD.curriculum_id, OLD.subject_id, OLD.is_required) THEN
            RAISE EXCEPTION 'Create a new curriculum offering instead' USING ERRCODE = '23514';
        END IF;
    ELSIF TG_TABLE_NAME = 'classrooms' THEN
        IF TG_OP = 'UPDATE' AND NEW.capacity < OLD.capacity AND (EXISTS (
            SELECT 1 FROM class_sections WHERE default_room_id = NEW.id AND max_students > NEW.capacity) OR EXISTS (
            SELECT 1 FROM timetable_slots s JOIN teaching_assignments a ON a.id = s.teaching_assignment_id
            JOIN class_sections c ON c.id = a.class_section_id WHERE s.classroom_id = NEW.id AND c.max_students > NEW.capacity)) THEN
            RAISE EXCEPTION 'Room capacity would invalidate a section' USING ERRCODE = '23514';
        END IF;
    ELSIF TG_TABLE_NAME = 'class_sections' THEN
        SELECT * INTO STRICT term_row FROM terms WHERE id = NEW.term_id;
        IF term_row.program_type <> 'k12_khmer' OR term_row.status NOT IN ('setup','open') THEN
            RAISE EXCEPTION 'Section requires editable K12 term' USING ERRCODE = '23514';
        END IF;
        IF NEW.default_room_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM classrooms WHERE id = NEW.default_room_id AND is_active AND capacity >= NEW.max_students) THEN
            RAISE EXCEPTION 'Section exceeds room capacity or room is inactive' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND ((NEW.term_id, NEW.curriculum_id) IS DISTINCT FROM (OLD.term_id, OLD.curriculum_id) OR NEW.max_students < OLD.max_students) THEN
            RAISE EXCEPTION 'Section scope and historical capacity cannot shrink' USING ERRCODE = '23514';
        END IF;
        IF EXISTS (SELECT 1 FROM timetable_slots s JOIN teaching_assignments a ON a.id=s.teaching_assignment_id
            JOIN classrooms r ON r.id=s.classroom_id WHERE a.class_section_id=NEW.id AND r.capacity < NEW.max_students) THEN
            RAISE EXCEPTION 'Section exceeds scheduled room capacity' USING ERRCODE = '23514';
        END IF;
        IF NEW.status = 'archived' AND (EXISTS (SELECT 1 FROM enrollments WHERE class_section_id = NEW.id AND status = 'active') OR
            EXISTS (SELECT 1 FROM teaching_assignments WHERE class_section_id = NEW.id AND status = 'active')) THEN
            RAISE EXCEPTION 'Section still has active placements or assignments' USING ERRCODE = '23514';
        END IF;
    ELSIF TG_TABLE_NAME = 'teaching_assignments' THEN
        SELECT * INTO STRICT section_row FROM class_sections WHERE id = NEW.class_section_id;
        SELECT * INTO STRICT term_row FROM terms WHERE id = section_row.term_id;
        SELECT * INTO STRICT offering FROM curriculum_subjects WHERE id = NEW.curriculum_subject_id;
        IF offering.curriculum_id <> section_row.curriculum_id OR NEW.start_date < term_row.start_date OR
           NEW.end_exclusive > term_row.end_exclusive OR term_row.status NOT IN ('setup','open') OR section_row.status <> 'active' THEN
            RAISE EXCEPTION 'Assignment must match editable section curriculum and term dates' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (NEW.teacher_id, NEW.class_section_id, NEW.curriculum_subject_id, NEW.start_date, NEW.end_exclusive) IS DISTINCT FROM
           (OLD.teacher_id, OLD.class_section_id, OLD.curriculum_subject_id, OLD.start_date, OLD.end_exclusive) THEN
            RAISE EXCEPTION 'Assignment scope and dates are immutable in Stage 2' USING ERRCODE = '23514';
        END IF;
        IF EXISTS (SELECT 1 FROM teaching_assignments a WHERE a.id <> NEW.id AND a.class_section_id = NEW.class_section_id
            AND a.curriculum_subject_id = NEW.curriculum_subject_id AND daterange(a.start_date,a.end_exclusive,'[)') && daterange(NEW.start_date,NEW.end_exclusive,'[)')) THEN
            RAISE EXCEPTION 'Overlapping primary assignment' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_enrollment_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE section_row class_sections; term_row terms;
BEGIN
    SELECT * INTO STRICT section_row FROM class_sections WHERE id = NEW.class_section_id;
    SELECT * INTO STRICT term_row FROM terms WHERE id = section_row.term_id;
    IF term_row.status NOT IN ('setup','open') OR section_row.status <> 'active' OR
       NEW.start_date < term_row.start_date OR NEW.end_exclusive > term_row.end_exclusive THEN
        RAISE EXCEPTION 'Enrollment requires editable section and contained dates' USING ERRCODE = '23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM student_profiles WHERE id = NEW.student_id AND is_active AND status = 'active') THEN
        RAISE EXCEPTION 'Enrollment requires an active student profile' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' AND ((NEW.student_id, NEW.class_section_id, NEW.start_date) IS DISTINCT FROM
       (OLD.student_id, OLD.class_section_id, OLD.start_date) OR NEW.end_exclusive > OLD.end_exclusive) THEN
        RAISE EXCEPTION 'Placement identity cannot change or expand' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' AND (EXISTS (
        SELECT 1 FROM attendance_records r JOIN attendance_sessions s ON s.id = r.attendance_session_id
        WHERE r.enrollment_id = NEW.id AND s.local_date >= NEW.end_exclusive) OR EXISTS (
        SELECT 1 FROM student_scores s JOIN assessments a ON a.id = s.assessment_id
        WHERE s.enrollment_id = NEW.id AND a.local_date >= NEW.end_exclusive)) THEN
        RAISE EXCEPTION 'Placement change would invalidate historical eligibility' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (SELECT 1 FROM enrollments e WHERE e.student_id = NEW.student_id AND e.id <> NEW.id
        AND daterange(e.start_date,e.end_exclusive,'[)') && daterange(NEW.start_date,NEW.end_exclusive,'[)')) THEN
        RAISE EXCEPTION 'Overlapping K12 placement' USING ERRCODE = '23514';
    END IF;
    -- Occupancy can increase only at the new start or an existing segment start.
    IF EXISTS (SELECT 1 FROM (
        SELECT NEW.start_date AS d UNION SELECT start_date FROM enrollments
        WHERE class_section_id = NEW.class_section_id AND id <> NEW.id AND start_date >= NEW.start_date AND start_date < NEW.end_exclusive
    ) boundaries WHERE (SELECT count(*) FROM enrollments e WHERE e.class_section_id = NEW.class_section_id
        AND e.id <> NEW.id AND e.start_date <= boundaries.d AND e.end_exclusive > boundaries.d) >= section_row.max_students) THEN
        RAISE EXCEPTION 'Section capacity exceeded within interval' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_slot_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE assignment teaching_assignments; term_row terms;
BEGIN
    SELECT * INTO STRICT assignment FROM teaching_assignments WHERE id = NEW.teaching_assignment_id;
    SELECT t.* INTO STRICT term_row FROM terms t JOIN class_sections c ON c.term_id = t.id WHERE c.id = assignment.class_section_id;
    IF term_row.status NOT IN ('setup','open') OR assignment.status <> 'active' OR NEW.start_date < assignment.start_date OR NEW.end_exclusive > assignment.end_exclusive THEN
        RAISE EXCEPTION 'Slot must be inside editable assignment dates' USING ERRCODE = '23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM classrooms r JOIN class_sections c ON c.id = assignment.class_section_id
                   WHERE r.id = NEW.classroom_id AND r.is_active AND r.capacity >= c.max_students) THEN
        RAISE EXCEPTION 'Slot room is inactive or too small' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' AND (NEW.teaching_assignment_id,NEW.classroom_id,NEW.weekday,NEW.start_time,NEW.end_time,NEW.start_date,NEW.end_exclusive) IS DISTINCT FROM
       (OLD.teaching_assignment_id,OLD.classroom_id,OLD.weekday,OLD.start_time,OLD.end_time,OLD.start_date,OLD.end_exclusive) THEN
        RAISE EXCEPTION 'Create a new slot instead of rewriting recurrence history' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (
        SELECT 1 FROM timetable_slots s JOIN teaching_assignments a ON a.id = s.teaching_assignment_id
        WHERE s.id <> NEW.id AND s.weekday = NEW.weekday AND s.start_time < NEW.end_time AND NEW.start_time < s.end_time
        AND (a.teacher_id = assignment.teacher_id OR a.class_section_id = assignment.class_section_id OR s.classroom_id = NEW.classroom_id)
        AND greatest(s.start_date,NEW.start_date) + ((NEW.weekday - (extract(isodow FROM greatest(s.start_date,NEW.start_date))::int - 1) + 7) % 7)
            < least(s.end_exclusive,NEW.end_exclusive)
    ) THEN
        RAISE EXCEPTION 'Recurring teacher, room or section conflict' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_policy_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE policy grading_policies; term_row terms; policy_id bigint; thresholds_valid boolean;
BEGIN
    IF TG_TABLE_NAME = 'grading_policies' THEN
        SELECT * INTO STRICT term_row FROM terms WHERE id = NEW.term_id;
        IF term_row.status NOT IN ('setup','open') THEN
            RAISE EXCEPTION 'Policy term is not editable' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (OLD.status = 'frozen' OR (NEW.term_id,NEW.policy_version) IS DISTINCT FROM (OLD.term_id,OLD.policy_version)) THEN
            RAISE EXCEPTION 'Frozen policy or policy identity is immutable' USING ERRCODE = '23514';
        END IF;
        SELECT count(*) >= 2 AND bool_and(jsonb_typeof(value) = 'number') INTO thresholds_valid FROM jsonb_each(NEW.thresholds);
        IF NOT coalesce(thresholds_valid,false) THEN
            RAISE EXCEPTION 'Thresholds must contain at least two numeric bands' USING ERRCODE = '23514';
        END IF;
        IF EXISTS (SELECT 1 FROM jsonb_each_text(NEW.thresholds) WHERE value::numeric NOT BETWEEN 0 AND 100)
           OR (SELECT count(*) <> count(DISTINCT value::numeric) FROM jsonb_each_text(NEW.thresholds)) THEN
            RAISE EXCEPTION 'Thresholds require distinct values in 0..100' USING ERRCODE = '23514';
        END IF;
        IF NEW.status = 'frozen' THEN
            IF NOT EXISTS (SELECT 1 FROM jsonb_each_text(NEW.thresholds) WHERE value::numeric = 0) THEN
                RAISE EXCEPTION 'Frozen thresholds require a zero floor' USING ERRCODE = '23514';
            END IF;
            IF EXISTS (SELECT 1 FROM class_sections c JOIN curriculum_subjects cs ON cs.curriculum_id = c.curriculum_id
                WHERE c.term_id = NEW.term_id AND cs.is_required AND NOT EXISTS (
                    SELECT 1 FROM policy_subjects ps WHERE ps.grading_policy_id = NEW.id AND ps.curriculum_subject_id = cs.id AND ps.is_required)) THEN
                RAISE EXCEPTION 'Frozen policy is missing required curriculum offerings' USING ERRCODE = '23514';
            END IF;
            IF NOT EXISTS (SELECT 1 FROM policy_subjects WHERE grading_policy_id = NEW.id) OR EXISTS (
                SELECT 1 FROM policy_subjects ps LEFT JOIN assessments a ON a.policy_subject_id = ps.id
                WHERE ps.grading_policy_id = NEW.id GROUP BY ps.id HAVING coalesce(sum(a.weight),0) <> 100) THEN
                RAISE EXCEPTION 'Every policy offering needs assessment weights totaling exactly 100' USING ERRCODE = '23514';
            END IF;
            IF NOT EXISTS (SELECT 1 FROM users WHERE id = NEW.approved_by AND role = 'academic_admin' AND is_active) THEN
                RAISE EXCEPTION 'Policy approval requires active academic admin' USING ERRCODE = '23514';
            END IF;
        END IF;
    ELSE
        IF TG_TABLE_NAME = 'policy_subjects' THEN
            policy_id := NEW.grading_policy_id;
            IF TG_OP = 'UPDATE' AND (NEW.grading_policy_id,NEW.curriculum_subject_id) IS DISTINCT FROM (OLD.grading_policy_id,OLD.curriculum_subject_id) THEN
                RAISE EXCEPTION 'Policy offering identity is immutable' USING ERRCODE = '23514';
            END IF;
        ELSE
            SELECT grading_policy_id INTO STRICT policy_id FROM policy_subjects WHERE id = NEW.policy_subject_id;
            IF TG_OP = 'UPDATE' AND NEW.policy_subject_id <> OLD.policy_subject_id THEN
                RAISE EXCEPTION 'Assessment cannot move between policy offerings' USING ERRCODE = '23514';
            END IF;
        END IF;
        SELECT * INTO STRICT policy FROM grading_policies WHERE id = policy_id;
        SELECT * INTO STRICT term_row FROM terms WHERE id = policy.term_id;
        IF policy.status = 'frozen' OR term_row.status NOT IN ('setup','open') THEN
            RAISE EXCEPTION 'Frozen policy children cannot change' USING ERRCODE = '23514';
        END IF;
        IF TG_TABLE_NAME = 'assessments' THEN
            IF NEW.local_date < term_row.start_date OR NEW.local_date >= term_row.end_exclusive THEN
                RAISE EXCEPTION 'Assessment date must be inside term' USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_attendance_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE session_row attendance_sessions; slot timetable_slots; assignment teaching_assignments;
        placement enrollments; term_row terms;
BEGIN
    IF TG_TABLE_NAME = 'attendance_sessions' THEN
        session_row := NEW;
        IF TG_OP = 'UPDATE' AND OLD.status = 'submitted' AND NEW.status <> 'locked' THEN
            RAISE EXCEPTION 'Submitted attendance can only be locked in Stage 2' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (OLD.status IN ('locked','cancelled') OR
            (NEW.timetable_slot_id,NEW.local_date,NEW.scheduled_end_at) IS DISTINCT FROM (OLD.timetable_slot_id,OLD.local_date,OLD.scheduled_end_at)) THEN
            RAISE EXCEPTION 'Attendance history requires a correction revision' USING ERRCODE = '23514';
        END IF;
    ELSE
        SELECT * INTO STRICT session_row FROM attendance_sessions WHERE id = NEW.attendance_session_id;
        IF session_row.status <> 'draft' THEN
            RAISE EXCEPTION 'Only draft attendance can be edited in this stage' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (NEW.attendance_session_id,NEW.enrollment_id) IS DISTINCT FROM (OLD.attendance_session_id,OLD.enrollment_id) THEN
            RAISE EXCEPTION 'Attendance mark identity is immutable' USING ERRCODE = '23514';
        END IF;
    END IF;
    SELECT * INTO STRICT slot FROM timetable_slots WHERE id = session_row.timetable_slot_id;
    SELECT * INTO STRICT assignment FROM teaching_assignments WHERE id = slot.teaching_assignment_id;
    SELECT t.* INTO STRICT term_row FROM terms t JOIN class_sections c ON c.term_id = t.id WHERE c.id = assignment.class_section_id;
    IF term_row.status NOT IN ('setup','open') OR session_row.local_date < slot.start_date OR session_row.local_date >= slot.end_exclusive
        OR extract(isodow FROM session_row.local_date)::int - 1 <> slot.weekday
        OR session_row.local_date > (current_timestamp AT TIME ZONE 'Asia/Phnom_Penh')::date
        OR session_row.scheduled_end_at <> ((session_row.local_date + slot.end_time) AT TIME ZONE 'Asia/Phnom_Penh') THEN
        RAISE EXCEPTION 'Invalid attendance recurrence, date, UTC end or locked term' USING ERRCODE = '23514';
    END IF;
    IF TG_TABLE_NAME = 'attendance_records' THEN
        SELECT * INTO STRICT placement FROM enrollments WHERE id = NEW.enrollment_id;
        IF placement.class_section_id <> assignment.class_section_id OR session_row.local_date < placement.start_date OR session_row.local_date >= placement.end_exclusive THEN
            RAISE EXCEPTION 'Attendance requires dated enrollment in the session section' USING ERRCODE = '23514';
        END IF;
    ELSIF NEW.status IN ('submitted','locked') THEN
        IF NEW.submitted_at IS NULL OR NEW.submitted_by IS NULL OR EXISTS (
            SELECT 1 FROM enrollments e WHERE e.class_section_id = assignment.class_section_id AND e.start_date <= NEW.local_date AND e.end_exclusive > NEW.local_date
            AND NOT EXISTS (SELECT 1 FROM attendance_records r WHERE r.attendance_session_id = NEW.id AND r.enrollment_id = e.id AND r.status <> 'unmarked')) THEN
            RAISE EXCEPTION 'Submission requires a complete explicitly marked roster' USING ERRCODE = '23514';
        END IF;
        IF TG_OP = 'INSERT' THEN
            RAISE EXCEPTION 'Create draft attendance before submission' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION sms_score_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE book gradebooks; assignment teaching_assignments; policy grading_policies;
        assessment assessments; offering policy_subjects; placement enrollments; term_row terms;
BEGIN
    IF TG_TABLE_NAME = 'gradebooks' THEN
        book := NEW;
        IF TG_OP = 'UPDATE' AND (NEW.teaching_assignment_id,NEW.grading_policy_id) IS DISTINCT FROM (OLD.teaching_assignment_id,OLD.grading_policy_id) THEN
            RAISE EXCEPTION 'Gradebook scope is immutable' USING ERRCODE = '23514';
        END IF;
        -- Review/return/correction services are not implemented in this stage.
        IF TG_OP = 'UPDATE' AND OLD.status IN ('submitted','approved') THEN
            RAISE EXCEPTION 'Submitted books require the later review workflow' USING ERRCODE = '23514';
        END IF;
        IF NEW.status = 'submitted' AND (NEW.submitted_by IS NULL OR NEW.submitted_at IS NULL) THEN
            RAISE EXCEPTION 'Submission actor and time are required' USING ERRCODE = '23514';
        END IF;
        IF NEW.status IN ('approved','returned') THEN
            RAISE EXCEPTION 'Review workflow not enabled in Stage 2' USING ERRCODE = '23514';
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
        IF NEW.status = 'submitted' AND EXISTS (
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
           assessment.local_date < assignment.start_date OR assessment.local_date >= assignment.end_exclusive OR NEW.score > assessment.max_score THEN
            RAISE EXCEPTION 'Score violates policy, maximum or dated eligibility' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;

DO $install$
DECLARE t text; guard text;
BEGIN
    FOREACH t IN ARRAY ARRAY['users','student_profiles','teacher_profiles','guardian_profiles','guardian_links',
        'school_settings','academic_years','terms','grade_levels','curricula','subjects','curriculum_subjects',
        'classrooms','class_sections','enrollments','teaching_assignments','timetable_slots','attendance_sessions',
        'attendance_records','grading_policies','policy_subjects','assessments','gradebooks','student_scores','course_programs'] LOOP
        EXECUTE format('CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON %I FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write()', t);
        EXECUTE format('CREATE TRIGGER z_version BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION sms_stamp_version()', t);
        EXECUTE format('CREATE TRIGGER no_delete BEFORE DELETE ON %I FOR EACH ROW EXECUTE FUNCTION sms_preserve_row()', t);
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (version > 0)', t, 'ck_' || t || '_positive_version');
        guard := CASE
            WHEN t IN ('users','student_profiles','teacher_profiles','guardian_profiles') THEN 'sms_identity_guard'
            WHEN t = 'guardian_links' THEN 'sms_guardian_guard'
            WHEN t IN ('academic_years','terms','curricula','curriculum_subjects','classrooms','class_sections','teaching_assignments') THEN 'sms_structure_guard'
            WHEN t = 'enrollments' THEN 'sms_enrollment_guard'
            WHEN t = 'timetable_slots' THEN 'sms_slot_guard'
            WHEN t IN ('grading_policies','policy_subjects','assessments') THEN 'sms_policy_guard'
            WHEN t IN ('attendance_sessions','attendance_records') THEN 'sms_attendance_guard'
            WHEN t IN ('gradebooks','student_scores') THEN 'sms_score_guard'
            ELSE NULL END;
        IF guard IS NOT NULL THEN
            EXECUTE format('CREATE TRIGGER domain_guard BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION %I()', t, guard);
        END IF;
    END LOOP;
    CREATE TRIGGER immutable_audit BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION sms_preserve_row();
END $install$;
-- Functions are trigger-only, invoker rights; no SECURITY DEFINER escalation.
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC, sms_app_user;
