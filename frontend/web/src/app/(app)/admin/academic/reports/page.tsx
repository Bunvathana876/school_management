import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { ReportTable } from "@/components/report-table";
import { PageHeader } from "@/components/ui";
import type { ReportRow } from "@/lib/types";

export const metadata: Metadata = { title: "Report cards" };

export default async function ReportsPage() {
  const { rows } = await apiGet<{ rows: ReportRow[] }>("/admin/academic/reports");
  return (
    <>
      <PageHeader
        title="Report cards"
        titleKh="សៀវភៅតាមដាន"
        description="Sample / demonstration reports from published terms. Each PDF download is authorized again by the server."
      />
      <ReportTable rows={rows} showStudent />
    </>
  );
}
