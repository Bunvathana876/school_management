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
        description="Students, scheduling, attendance, examinations and published reports."
      />

      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Students" value={m.students_count} />
        <Stat label="Teachers" value={m.teachers_count} />
        <Stat label="Guardians" value={m.guardians_count} />
        <Stat label="Active enrollments" value={m.active_enrollments} />
      </dl>

      <div className="grid gap-4 lg:grid-cols-3">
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
            <Row label="Draft (unsubmitted)" value={m.attendance_drafts} />
            <Row label="Pending parent links" value={m.links_pending} />
          </dl>
        </Card>

        <Card title="Examinations">
          <dl className="space-y-2 text-sm">
            <Row label="Gradebooks" value={m.gradebooks_total} />
            <Row label="Awaiting review" value={m.gradebooks_submitted} />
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

function Row({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted">{label}</dt>
      <dd className="font-medium tabular-nums text-navy">{value}</dd>
    </div>
  );
}
