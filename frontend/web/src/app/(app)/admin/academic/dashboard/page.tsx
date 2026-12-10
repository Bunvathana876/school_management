import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { Card, PageHeader, Stat } from "@/components/ui";
import type { AcademicMetrics } from "@/lib/types";

export const metadata: Metadata = { title: "Academic Admin" };

const CATALOGS: { key: string; label: string }[] = [
  { key: "years", label: "Academic years" },
  { key: "terms", label: "Terms" },
  { key: "grades", label: "Grade levels" },
  { key: "curricula", label: "Curricula" },
  { key: "subjects", label: "Subjects" },
  { key: "classrooms", label: "Classrooms" },
  { key: "classes", label: "Classes" },
];

export default async function AcademicDashboard() {
  const m = await apiGet<AcademicMetrics>("/admin/academic/metrics");
  return (
    <>
      <PageHeader
        title="Academic operations"
        titleKh="ប្រតិបត្តិការសិក្សា"
        description="Review work that needs attention, then browse school records."
      />

      <section aria-labelledby="attention-title" className="mb-6">
        <h2 id="attention-title" className="mb-3 text-base font-semibold">
          Needs attention
        </h2>
        <div className="grid gap-3 md:grid-cols-3">
          <Task
            count={m.gradebooks_submitted}
            label="Gradebooks awaiting review"
            href="/admin/academic/gradebooks"
            action="Review gradebooks"
          />
          <Task
            count={m.attendance_drafts}
            label="Attendance drafts"
            href="/admin/academic/attendance"
            action="View attendance"
          />
          <Task
            count={m.links_pending}
            label="Pending parent links"
            href="/admin/academic/parent-links"
            action="Review parent links"
          />
        </div>
      </section>

      <h2 className="mb-3 text-base font-semibold">School overview</h2>
      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Students" value={m.students_count} />
        <Stat label="Teachers" value={m.teachers_count} />
        <Stat label="Guardians" value={m.guardians_count} />
        <Stat label="Active enrollments" value={m.active_enrollments} />
      </dl>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Catalogs">
          <dl className="divide-y divide-line">
            {CATALOGS.map((item) => (
              <div key={item.key} className="flex justify-between py-2 text-sm">
                <dt>
                  <a
                    href={`/admin/academic/resources/${item.key}`}
                    className="text-brand hover:underline"
                  >
                    {item.label}
                  </a>
                </dt>
                <dd className="font-medium tabular-nums">
                  {m.resource_counts[item.key] ?? 0}
                </dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card title="Scheduling & attendance">
          <dl className="space-y-2 text-sm">
            <Row label="Active teaching assignments" value={m.assignments_count} />
            <Row label="Active timetable slots" value={m.slots_count} />
            <Row label="Attendance sessions" value={m.attendance_total} />
            <Row label="Gradebooks" value={m.gradebooks_total} />
            <Row label="Published report cards" value={m.published_reports} />
          </dl>
          <a
            href="/admin/academic/publications"
            className="mt-3 inline-block text-sm text-brand underline"
          >
            Publication workflow →
          </a>
        </Card>
      </div>
    </>
  );
}

function Task({
  count,
  label,
  href,
  action,
}: {
  count: number;
  label: string;
  href: string;
  action: string;
}) {
  return (
    <a
      href={href}
      className="rounded-lg border border-line bg-white p-4 hover:border-brand focus-visible:outline-2"
    >
      <span className="block text-3xl font-semibold tabular-nums">{count}</span>
      <span className="mt-1 block text-sm text-muted">{label}</span>
      <span className="mt-3 block text-sm font-medium text-brand">{action} →</span>
    </a>
  );
}

function Row({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted">{label}</dt>
      <dd className="font-medium tabular-nums text-navy">{value}</dd>
    </div>
  );
}
