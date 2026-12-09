-- Refuse destructive downgrade even if called by a trusted owner.
DO $guard$
DECLARE t text; populated boolean;
BEGIN
    FOREACH t IN ARRAY ARRAY['academic_years', 'classrooms', 'course_programs', 'grade_levels', 'subjects', 'users', 'audit_logs', 'curricula', 'guardian_profiles', 'school_settings', 'student_profiles', 'teacher_profiles', 'terms', 'class_sections', 'curriculum_subjects', 'grading_policies', 'guardian_links', 'enrollments', 'policy_subjects', 'teaching_assignments', 'assessments', 'gradebooks', 'timetable_slots', 'attendance_sessions', 'student_scores', 'attendance_records'] LOOP
        EXECUTE format('LOCK TABLE %I IN ACCESS EXCLUSIVE MODE',t);
        EXECUTE format('SELECT EXISTS (SELECT 1 FROM %I)',t) INTO populated;
        IF populated THEN
            RAISE EXCEPTION 'Downgrade refuses populated schema; use a reviewed forward repair or restore';
        END IF;
    END LOOP;
END $guard$;
