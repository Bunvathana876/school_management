import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { PageHeader } from "@/components/ui";
import { WeekGrid } from "@/components/week-grid";
import type { TeacherWeek } from "@/lib/types";

export const metadata: Metadata = { title: "Weekly schedule" };

export default async function TeacherSchedulePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const query = await searchParams;
  const weekParam = typeof query.week === "string" ? query.week : "";
  const week = await apiGet<TeacherWeek>(
    `/teacher/week${weekParam ? `?week=${encodeURIComponent(weekParam)}` : ""}`,
  );
  return (
    <>
      <PageHeader
        title="Weekly schedule"
        titleKh="កាលវិភាគប្រចាំសប្តាហ៍"
        description="Your assigned lessons. Open a lesson to record attendance on the secure sheet."
      />
      <WeekGrid week={week} />
    </>
  );
}
