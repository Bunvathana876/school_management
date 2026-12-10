import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { ReportTable } from "@/components/report-table";
import { PageHeader } from "@/components/ui";
import type { ReportRow, SessionInfo } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Report cards") };
}

export default async function PortalReportsPage() {
  const { locale, tr } = await getTranslator();
  const [{ rows }, { user }] = await Promise.all([
    apiGet<{ rows: ReportRow[] }>("/portal/reports"),
    apiGet<SessionInfo>("/session"),
  ]);
  // A guardian may have several children, so show whose report each row is.
  const showStudent = user.role === "parent";
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Academic results")}
        titleKh="លទ្ធផលសិក្សា"
        description={tr("Published results only. Each report card is a sample / demonstration document authorized for your account.")}
      />
      <ReportTable locale={locale} rows={rows} showStudent={showStudent} />
    </>
  );
}
