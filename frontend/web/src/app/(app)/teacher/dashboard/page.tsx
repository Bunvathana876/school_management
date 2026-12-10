import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { Card, PageHeader, Stat } from "@/components/ui";
import { WeekGrid } from "@/components/week-grid";
import type { TeacherMetrics, TeacherWeek } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Teacher") };
}

export default async function TeacherDashboard() {
  const { locale, tr } = await getTranslator();
  const [metrics, week] = await Promise.all([
    apiGet<TeacherMetrics>("/teacher/metrics"),
    apiGet<TeacherWeek>("/teacher/week"),
  ]);
  const books = metrics.gradebooks;
  return (
    <>
      <PageHeader
        locale={locale}
        title={
          metrics.profile
            ? locale === "km"
              ? `សូមស្វាគមន៍, ${metrics.profile.name_kh}`
              : `Welcome, ${metrics.profile.name_en ?? metrics.profile.code}`
            : tr("Teacher")
        }
        titleKh={metrics.profile?.name_kh}
        description={tr("Your classes this week and your gradebooks. Attendance and scores open the secure marking sheet.")}
      />

      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={tr("Gradebooks")} value={books.total} />
        <Stat label={tr("Draft")} value={books.draft} />
        <Stat label={tr("Awaiting review")} value={books.submitted} />
        <Stat label={tr("Returned to you")} value={books.returned} />
      </dl>

      <Card title={tr("This week")}>
        <WeekGrid locale={locale} week={week} />
      </Card>
    </>
  );
}
