import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { Card, PageHeader, Stat } from "@/components/ui";
import type { AcademicMetrics } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Academic Admin") };
}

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
  const { locale, tr } = await getTranslator();
  const m = await apiGet<AcademicMetrics>("/admin/academic/metrics");
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Academic operations")}
        titleKh="ប្រតិបត្តិការសិក្សា"
        description={tr("Review work that needs attention, then browse school records.")}
      />

      <section aria-labelledby="attention-title" className="mb-6">
        <h2 id="attention-title" className="mb-3 text-base font-semibold">
          {tr("Needs attention")}
        </h2>
        <div className="grid gap-3 md:grid-cols-3">
          <Task
            count={m.gradebooks_submitted}
            label={tr("Gradebooks awaiting review")}
            href="/admin/academic/gradebooks"
            action={tr("Review gradebooks")}
          />
          <Task
            count={m.attendance_drafts}
            label={tr("Attendance drafts")}
            href="/admin/academic/attendance"
            action={tr("View attendance")}
          />
          <Task
            count={m.links_pending}
            label={tr("Pending parent links")}
            href="/admin/academic/parent-links"
            action={tr("Review parent links")}
          />
        </div>
      </section>

      <h2 className="mb-3 text-base font-semibold">{tr("School overview")}</h2>
      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={tr("Students")} value={m.students_count} />
        <Stat label={tr("Teachers")} value={m.teachers_count} />
        <Stat label={tr("Guardians")} value={m.guardians_count} />
        <Stat label={tr("Active enrollments")} value={m.active_enrollments} />
      </dl>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={tr("Catalogs")}>
          <dl className="divide-y divide-line">
            {CATALOGS.map((item) => (
              <div key={item.key} className="flex justify-between py-2 text-sm">
                <dt>
                  <a
                    href={`/admin/academic/resources/${item.key}`}
                    className="inline-flex min-h-11 items-center font-medium text-brand hover:underline"
                  >
                    {tr(item.label)}
                  </a>
                </dt>
                <dd className="font-medium tabular-nums">
                  {m.resource_counts[item.key] ?? 0}
                </dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card title={tr("Scheduling & attendance")}>
          <dl className="space-y-2 text-sm">
            <Row label={tr("Active teaching assignments")} value={m.assignments_count} />
            <Row label={tr("Active timetable slots")} value={m.slots_count} />
            <Row label={tr("Attendance sessions")} value={m.attendance_total} />
            <Row label={tr("Gradebooks")} value={m.gradebooks_total} />
            <Row label={tr("Published report cards")} value={m.published_reports} />
          </dl>
          <a
            href="/admin/academic/publications"
            className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-brand underline"
          >
            {tr("Publication workflow")} →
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
      className="rounded-xl border border-line bg-white p-5 shadow-sm transition-colors hover:border-brand hover:bg-brand/5 focus-visible:outline-2"
    >
      <span className="block text-3xl font-semibold tabular-nums">{count}</span>
      <span className="mt-1 block text-sm text-muted">{label}</span>
      <span className="mt-3 block text-sm font-semibold text-brand">{action} →</span>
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
