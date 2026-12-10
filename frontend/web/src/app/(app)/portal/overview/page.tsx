import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { ChildSwitcher } from "@/components/child-switcher";
import { Card, Empty, PageHeader, Stat } from "@/components/ui";
import type { PortalOverview } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Overview") };
}

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default async function PortalOverviewPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale, tr } = await getTranslator();
  const query = await searchParams;
  const child = typeof query.student_id === "string" ? query.student_id : "";
  const data = await apiGet<PortalOverview>(
    `/portal/overview${child ? `?student_id=${encodeURIComponent(child)}` : ""}`,
  );

  if (!data.student) {
    return (
      <>
        <PageHeader locale={locale} title={tr("Overview")} titleKh="ទិដ្ឋភាពទូទៅ" />
        <Empty message={tr("No student record is linked to this account yet. Please contact the school office.")} />
      </>
    );
  }

  const { student, placement, attendance, lessons } = data;
  return (
    <>
      <PageHeader
        locale={locale}
        title={locale === "km" ? student.full_name_kh : student.full_name_en ?? student.student_code}
        titleKh={student.full_name_kh}
        description={placement ? `${placement.section_code} · ${placement.term}` : undefined}
      />
      <ChildSwitcher locale={locale} students={data.children} selected={student.id} basePath="/portal/overview" />

      {attendance ? (
        <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-5">
          <Stat label={tr("Attendance rate")} value={attendance.rate ? `${attendance.rate}%` : "—"} />
          <Stat label={tr("Present")} value={attendance.present ?? "—"} />
          <Stat label={tr("Late")} value={attendance.late ?? "—"} />
          <Stat label={tr("Absent")} value={attendance.absent ?? "—"} />
          <Stat label={tr("Excused")} value={attendance.excused ?? "—"} />
        </dl>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={tr("Class information")}>
          {placement ? (
            <dl className="space-y-2 text-sm">
              <Row label={tr("Student code")} value={student.student_code} />
              <Row label={tr("Class")} value={placement.section_code} />
              <Row label={tr("Khmer class name")} value={placement.section_name_kh} khmer />
              <Row label={tr("Term")} value={placement.term} />
              <Row label={tr("Homeroom teacher")} value={placement.homeroom_kh ?? "—"} khmer />
            </dl>
          ) : (
            <Empty message={tr("No active class enrollment for today.")} />
          )}
        </Card>

        <Card title={tr("This week's lessons")}>
          {lessons.length === 0 ? (
            <Empty message={tr("No lessons scheduled this week.")} />
          ) : (
            <ul className="divide-y divide-line text-sm">
              {lessons.map((lesson, index) => (
                <li key={`${lesson.date}-${lesson.start_time}-${index}`} className="flex justify-between gap-3 py-2">
                  <span>
                    <span className="font-medium">{tr(DAYS[lesson.weekday] ?? lesson.date)}</span>{" "}
                    <span lang="km" className="text-muted">{lesson.subject_name_kh}</span>
                  </span>
                  <span className="shrink-0 tabular-nums text-muted">
                    {lesson.start_time}–{lesson.end_time}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}

function Row({ label, value, khmer }: { label: string; value: string; khmer?: boolean }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted">{label}</dt>
      <dd className="text-right font-medium text-navy" lang={khmer ? "km" : undefined}>
        {value}
      </dd>
    </div>
  );
}
