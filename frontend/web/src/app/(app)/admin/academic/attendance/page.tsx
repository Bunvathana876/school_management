import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { AttendanceSessionRow, Page } from "@/lib/types";

export const metadata: Metadata = { title: "Attendance" };

export default async function AttendancePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const query = await searchParams;
  const page = Number(typeof query.page === "string" ? query.page : "") || 1;
  const data = await apiGet<Page<AttendanceSessionRow>>(`/admin/academic/attendance?page=${page}`);
  return (
    <>
      <PageHeader
        title="Attendance sessions"
        titleKh="វត្តមាន"
        description="Submitted attendance is history. Corrections create an audited revision and keep the original mark."
      />
      <DataTable
        rows={data.rows}
        rowKey={(row) => row.id}
        empty="No attendance has been recorded yet."
        columns={[
          { header: "Date", cell: (row) => <span className="tabular-nums">{row.local_date}</span> },
          { header: "Class", cell: (row) => <span className="font-medium">{row.section_code}</span> },
          { header: "Status", cell: (row) => <Badge tone={statusTone(row.status)}>{row.status}</Badge> },
          { header: "Review", cell: (row) => <QuietLink href={row.detail_href}>Open roster</QuietLink> },
        ]}
      />
      <Pager page={data.page} pages={data.pages} total={data.total} basePath="/admin/academic/attendance" />
    </>
  );
}
