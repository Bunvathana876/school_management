import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { ReportTable } from "@/components/report-table";
import { PageHeader } from "@/components/ui";
import type { ReportRow } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Report cards") };
}

export default async function ReportsPage() {
  const { locale, tr } = await getTranslator();
  const { rows } = await apiGet<{ rows: ReportRow[] }>("/admin/academic/reports");
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Report cards")}
        titleKh="របាយការណ៍លទ្ធផល"
        description={tr("Sample / demonstration reports from published terms. Each PDF download is authorized again by the server.")}
      />
      <ReportTable locale={locale} rows={rows} showStudent />
    </>
  );
}
