/** Shapes returned by frontend/integration/api.py. */

export type Role =
  | "super_admin"
  | "academic_admin"
  | "teacher"
  | "student"
  | "parent";

export interface NavItem {
  label: string;
  href: string;
  icon: string;
  active: boolean;
  /** True when the href is an original Flask form (CSRF / step-up intact). */
  flask?: boolean;
}

export interface NavGroup {
  group: string;
  items: NavItem[];
}

export interface SessionUser {
  user_code: string;
  role: Role;
  role_label_en: string;
  role_label_kh: string;
  mfa_enabled: boolean;
}

export interface SessionInfo {
  user: SessionUser;
}

export interface Page<T> {
  rows: T[];
  total: number;
  page: number;
  pages: number;
}

export interface SuperMetrics {
  total_users: number;
  active_users: number;
  inactive_users: number;
  mfa_users: number;
  pending_password_users: number;
  role_counts: Partial<Record<Role, number>>;
  audit_total: number;
  security_alerts: number;
}

export interface AccountRow {
  id: number;
  user_code: string;
  role: Role;
  is_active: boolean;
  mfa_enabled: boolean;
  must_change_password: boolean;
  full_name_kh: string | null;
  full_name_en: string | null;
}

export interface AuditRow {
  id: number;
  created_at: string;
  actor_code: string | null;
  action: string;
  target_table: string | null;
  target_id: number | null;
  reason: string | null;
}

export interface AcademicMetrics {
  resource_counts: Record<string, number>;
  students_count: number;
  teachers_count: number;
  guardians_count: number;
  active_enrollments: number;
  links_total: number;
  links_pending: number;
  assignments_count: number;
  slots_count: number;
  attendance_total: number;
  attendance_drafts: number;
  gradebooks_total: number;
  gradebooks_submitted: number;
  published_reports: number;
}

export interface ResourcePage extends Page<Record<string, unknown>> {
  resource: string;
  title: string;
  fields: string[];
}

export interface ParentLinkRow {
  id: number;
  status: string;
  relationship_kh: string;
  relationship_en: string | null;
  guardian_code: string;
  student_code: string;
}

export interface AttendanceSessionRow {
  id: number;
  local_date: string;
  status: string;
  section_code: string;
  detail_href: string;
}

export interface GradebookRow {
  id: number;
  status: string;
  section_code: string;
  subject_code: string;
  subject_name_kh: string;
  subject_name_en: string | null;
}

export interface PublicationTermRow {
  id: number;
  code: string;
  name: string;
  status: string;
  start_date: string;
  end_exclusive: string;
  published: boolean;
}

export interface ReportRow {
  id: number;
  student_id: number;
  student_code: string;
  student_name_kh: string;
  section_code: string | null;
  average: string | null;
  letter_grade: string | null;
  passed: boolean;
  rank: number | null;
  cohort_size: number | null;
  term: string | null;
  pdf_href: string;
}

export interface TeacherMetrics {
  profile: { code: string; name_kh: string; name_en: string | null } | null;
  gradebooks: {
    total: number;
    draft: number;
    returned: number;
    submitted: number;
    approved: number;
  };
}

export interface Lesson {
  slot_id: number;
  start_time: string;
  end_time: string;
  section_code: string;
  subject_name_kh: string;
  subject_name_en: string | null;
  room: string | null;
  status: string;
  available: boolean;
  today: boolean;
  sheet_href: string;
}

export interface TeacherWeek {
  week: string;
  today: string;
  days: { name: string; date: string; lessons: Lesson[] }[];
}

export interface PortalChild {
  id: number;
  student_code: string;
  full_name_kh: string;
  full_name_en: string | null;
}

export interface PortalOverview {
  children: PortalChild[];
  student: PortalChild | null;
  placement: {
    section_code: string;
    section_name_kh: string;
    term: string;
    homeroom_kh: string | null;
  } | null;
  attendance: {
    present: string | null;
    late: string | null;
    absent: string | null;
    excused: string | null;
    rate: string | null;
  } | null;
  lessons: {
    date: string;
    weekday: number;
    start_time: string;
    end_time: string;
    subject_name_kh: string;
    subject_name_en: string | null;
    teacher_name_kh: string | null;
    room: string | null;
  }[];
}
