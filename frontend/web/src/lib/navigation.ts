/**
 * Sidebar navigation per role.
 *
 * Navigation is presentation only — it never grants access. Flask authorizes
 * every route and every JSON read independently, so a link a role should not
 * have still ends in 403. Hrefs marked `flask: true` point at original
 * server-rendered forms that keep CSRF, step-up and confirmation intact.
 */
import type { NavGroup, Role } from "@/lib/types";
import { translate, type Locale } from "@/lib/i18n";

const NAV: Record<Role, NavGroup[]> = {
  super_admin: [
    {
      group: "Administration",
      items: [
        { label: "Dashboard", href: "/admin/super/dashboard", icon: "grid", active: false },
        { label: "User accounts", href: "/admin/super/users", icon: "users", active: false },
        { label: "Create account", href: "/admin/super/users/new", icon: "user-plus", active: false, flask: true },
        { label: "Security audit", href: "/admin/super/audit-logs", icon: "shield-check", active: false },
      ],
    },
  ],
  academic_admin: [
    {
      group: "Workspace",
      items: [
        { label: "Dashboard", href: "/admin/academic/dashboard", icon: "grid", active: false },
        { label: "Parent links", href: "/admin/academic/parent-links", icon: "link", active: false },
        { label: "CSV import", href: "/admin/academic/import", icon: "file-text", active: false, flask: true },
      ],
    },
    {
      group: "People & catalogs",
      items: [
        { label: "Classes", href: "/admin/academic/resources/classes", icon: "school", active: false },
        { label: "Subjects", href: "/admin/academic/resources/subjects", icon: "book-open", active: false },
        { label: "Curricula", href: "/admin/academic/resources/curricula", icon: "table", active: false },
        { label: "Grade levels", href: "/admin/academic/resources/grades", icon: "graduation-cap", active: false },
        { label: "Classrooms", href: "/admin/academic/resources/classrooms", icon: "school", active: false },
        { label: "Academic years", href: "/admin/academic/resources/years", icon: "calendar-days", active: false },
        { label: "Terms", href: "/admin/academic/resources/terms", icon: "calendar-days", active: false },
      ],
    },
    {
      group: "Scheduling & attendance",
      items: [
        { label: "Timetable", href: "/admin/academic/timetable", icon: "calendar-days", active: false, flask: true },
        { label: "Assignments", href: "/admin/academic/assignments", icon: "users", active: false, flask: true },
        { label: "Attendance", href: "/admin/academic/attendance", icon: "clipboard-check", active: false },
      ],
    },
    {
      group: "Examinations & reports",
      items: [
        { label: "Grading setup", href: "/admin/academic/grading", icon: "scroll-text", active: false, flask: true },
        { label: "Gradebooks", href: "/admin/academic/gradebooks", icon: "clipboard-check", active: false, flask: true },
        { label: "Publications", href: "/admin/academic/publications", icon: "file-text", active: false },
        { label: "Report cards", href: "/admin/academic/reports", icon: "file-text", active: false },
      ],
    },
  ],
  teacher: [
    {
      group: "Teaching",
      items: [
        { label: "Dashboard", href: "/teacher/dashboard", icon: "grid", active: false },
        { label: "Weekly schedule", href: "/teacher/schedule", icon: "calendar-days", active: false },
        { label: "Gradebooks", href: "/teacher/gradebooks", icon: "clipboard-check", active: false },
      ],
    },
  ],
  student: [
    {
      group: "Student portal",
      items: [
        { label: "Overview", href: "/portal/overview", icon: "grid", active: false },
        { label: "Class schedule", href: "/portal/schedule", icon: "calendar-days", active: false },
        { label: "Attendance", href: "/portal/attendance", icon: "clipboard-check", active: false, flask: true },
        { label: "Report cards", href: "/portal/reports", icon: "file-text", active: false },
      ],
    },
  ],
  parent: [
    {
      group: "Guardian portal",
      items: [
        { label: "Overview", href: "/portal/overview", icon: "grid", active: false },
        { label: "Class schedule", href: "/portal/schedule", icon: "calendar-days", active: false },
        { label: "Attendance", href: "/portal/attendance", icon: "clipboard-check", active: false, flask: true },
        { label: "Report cards", href: "/portal/reports", icon: "file-text", active: false },
      ],
    },
  ],
};

/** Marks the deepest matching link active, so sub-pages highlight their parent. */
export function navigationFor(role: Role, pathname: string, locale: Locale = "en"): NavGroup[] {
  const all = NAV[role].flatMap((group) => group.items.map((item) => item.href));
  const best = all
    .filter((href) => pathname === href || pathname.startsWith(`${href}/`))
    .sort((a, b) => b.length - a.length)[0];
  return NAV[role].map((group) => ({
    ...group,
    group: translate(locale, group.group),
    items: group.items.map((item) => ({
      ...item,
      label: translate(locale, item.label),
      active: item.href === best,
    })),
  }));
}
