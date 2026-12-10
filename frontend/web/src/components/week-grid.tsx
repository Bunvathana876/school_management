import { Badge, Empty, statusTone } from "@/components/ui";
import type { TeacherWeek } from "@/lib/types";
import { translate, type Locale } from "@/lib/i18n";

/** Teacher weekly schedule. Each lesson links to its Flask attendance sheet. */
export function WeekGrid({ week, locale = "en" }: { week: TeacherWeek; locale?: Locale }) {
  const hasLessons = week.days.some((day) => day.lessons.length > 0);
  if (!hasLessons) {
    return <Empty message={translate(locale, "No lessons scheduled this week.")} />;
  }
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      {week.days
        .filter((day) => day.lessons.length > 0)
        .map((day) => (
          <div key={day.date} className="rounded-lg border border-line">
            <div className="flex items-baseline justify-between border-b border-line px-3 py-2">
              <span className="text-sm font-semibold text-navy">{translate(locale, day.name)}</span>
              <span className="text-xs tabular-nums text-muted">{day.date}</span>
            </div>
            <ul className="divide-y divide-line">
              {day.lessons.map((lesson) => (
                <li key={lesson.slot_id} className="px-3 py-2.5 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="tabular-nums text-muted">
                      {lesson.start_time}–{lesson.end_time}
                    </span>
                    <Badge tone={statusTone(lesson.status)}>{translate(locale, lesson.status)}</Badge>
                  </div>
                  <div className="mt-1 font-medium text-navy">{lesson.section_code}</div>
                  <div lang="km" className="text-muted">
                    {lesson.subject_name_kh}
                  </div>
                  {lesson.room ? (
                    <div className="text-xs text-muted">{translate(locale, "Room")} {lesson.room}</div>
                  ) : null}
                  {lesson.available ? (
                    <a
                      href={lesson.sheet_href}
                      className="mt-1.5 inline-block text-sm font-medium text-brand hover:underline"
                    >
                      {translate(locale, lesson.status === "not opened" ? "Open attendance" : "Review attendance")} →
                    </a>
                  ) : (
                    <span className="mt-1.5 inline-block text-xs text-muted">
                      {translate(locale, "Attendance opens on the lesson day.")}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
    </div>
  );
}
