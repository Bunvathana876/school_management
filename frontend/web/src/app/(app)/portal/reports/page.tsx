import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { ReportTable } from "@/components/report-table";
import { PageHeader } from "@/components/ui";
import type { ReportRow, SessionInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Report cards" };

export default async function PortalReportsPage() {
  const [{ rows }, { user }] = await Promise.all([
    apiGet<{ rows: ReportRow[] }>("/portal/reports"),
    apiGet<SessionInfo>("/session"),
  ]);
  // A guardian may have several children, so show whose report each row is.
  const showStudent = user.role === "parent";
  return (
    <>
      <PageHeader
        title="Academic results"
        titleKh="លទ្ធផលសិក្សា"
        description="Published results only. Each report card is a sample / demonstration document authorized for your account."
      />
      <ReportTable rows={rows} showStudent={showStudent} />
    </>
  );
}
