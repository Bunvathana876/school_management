import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { PageHeader } from "@/components/ui";
import { WeekGrid } from "@/components/week-grid";
import type { TeacherWeek } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Weekly schedule") };
}

export default async function TeacherSchedulePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale, tr } = await getTranslator();
  const query = await searchParams;
  const weekParam = typeof query.week === "string" ? query.week : "";
  const week = await apiGet<TeacherWeek>(
    `/teacher/week${weekParam ? `?week=${encodeURIComponent(weekParam)}` : ""}`,
  );
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Weekly schedule")}
        titleKh="កាលវិភាគប្រចាំសប្តាហ៍"
        description={tr("Your assigned lessons. Open a lesson to record attendance on the secure sheet.")}
      />
      <WeekGrid locale={locale} week={week} />
    </>
  );
}
