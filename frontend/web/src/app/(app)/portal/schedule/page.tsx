import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { ChildSwitcher } from "@/components/child-switcher";
import { Empty, PageHeader } from "@/components/ui";
import type { PortalOverview } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Class schedule") };
}

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default async function PortalSchedulePage({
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
        <PageHeader locale={locale} title={tr("Class schedule")} titleKh="កាលវិភាគ" />
        <Empty message={tr("No student record is linked to this account yet.")} />
      </>
    );
  }
  const byDay = DAYS.map((name, weekday) => ({
    name,
    lessons: data.lessons.filter((lesson) => lesson.weekday === weekday),
  })).filter((day) => day.lessons.length > 0);

  return (
    <>
      <PageHeader locale={locale} title={tr("Class schedule")} titleKh="កាលវិភាគ" description={tr("This week's timetable.")} />
      <ChildSwitcher locale={locale} students={data.children} selected={data.student.id} basePath="/portal/schedule" />
      {byDay.length === 0 ? (
        <Empty message={tr("No lessons scheduled this week.")} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {byDay.map((day) => (
            <div key={day.name} className="rounded-lg border border-line bg-white">
              <h2 className="border-b border-line px-3 py-2 text-sm font-semibold text-navy">{tr(day.name)}</h2>
              <ul className="divide-y divide-line">
                {day.lessons.map((lesson, index) => (
                  <li key={`${lesson.start_time}-${index}`} className="px-3 py-2.5 text-sm">
                    <div className="flex justify-between gap-2">
                      <span lang="km" className="font-medium text-navy">{lesson.subject_name_kh}</span>
                      <span className="shrink-0 tabular-nums text-muted">
                        {lesson.start_time}–{lesson.end_time}
                      </span>
                    </div>
                    <div className="text-muted">
                      {lesson.teacher_name_kh ? <span lang="km">{lesson.teacher_name_kh}</span> : null}
                      {lesson.room ? <span> · {tr("Room")} {lesson.room}</span> : null}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
