import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { AttendanceSessionRow, Page } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Attendance") };
}

export default async function AttendancePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale, tr } = await getTranslator();
  const query = await searchParams;
  const page = Number(typeof query.page === "string" ? query.page : "") || 1;
  const data = await apiGet<Page<AttendanceSessionRow>>(`/admin/academic/attendance?page=${page}`);
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Attendance sessions")}
        titleKh="វត្តមាន"
        description={tr("Submitted attendance is history. Corrections create an audited revision and keep the original mark.")}
      />
      <DataTable
        rows={data.rows}
        rowKey={(row) => row.id}
        empty={tr("No attendance has been recorded yet.")}
        columns={[
          { header: tr("Date"), cell: (row) => <span className="tabular-nums">{row.local_date}</span> },
          { header: tr("Class"), cell: (row) => <span className="font-medium">{row.section_code}</span> },
          { header: tr("Status"), cell: (row) => <Badge tone={statusTone(row.status)}>{tr(row.status)}</Badge> },
          { header: tr("Review"), cell: (row) => <QuietLink href={row.detail_href}>{tr("Open roster")}</QuietLink> },
        ]}
      />
      <Pager locale={locale} page={data.page} pages={data.pages} total={data.total} basePath="/admin/academic/attendance" />
    </>
  );
}
