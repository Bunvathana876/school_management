import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { Card, PageHeader, Stat } from "@/components/ui";
import { WeekGrid } from "@/components/week-grid";
import type { TeacherMetrics, TeacherWeek } from "@/lib/types";

export const metadata: Metadata = { title: "Teacher" };

export default async function TeacherDashboard() {
  const [metrics, week] = await Promise.all([
    apiGet<TeacherMetrics>("/teacher/metrics"),
    apiGet<TeacherWeek>("/teacher/week"),
  ]);
  const books = metrics.gradebooks;
  return (
    <>
      <PageHeader
        title={
          metrics.profile ? `Welcome, ${metrics.profile.name_en ?? metrics.profile.code}` : "Teacher"
        }
        titleKh={metrics.profile?.name_kh}
        description="Your classes this week and your gradebooks. Attendance and scores open the secure marking sheet."
      />

      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Gradebooks" value={books.total} />
        <Stat label="Draft" value={books.draft} />
        <Stat label="Awaiting review" value={books.submitted} />
        <Stat label="Returned to you" value={books.returned} />
      </dl>

      <Card title="This week">
        <WeekGrid week={week} />
      </Card>
    </>
  );
}
