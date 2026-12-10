import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable } from "@/components/table";
import { Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { PublicationTermRow } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Publications") };
}

export default async function PublicationsPage() {
  const { locale, tr } = await getTranslator();
  const { rows } = await apiGet<{ rows: PublicationTermRow[] }>("/admin/academic/publications");
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Result publication")}
        titleKh="ការផ្សព្វផ្សាយលទ្ធផល"
        description={tr("Publishing needs an ended term, approved gradebooks and complete attendance. Review and confirmation run on the secure server pages; a published term is locked.")}
      />
      <DataTable
        rows={rows}
        rowKey={(row) => row.id}
        empty={tr("No K–12 terms yet.")}
        columns={[
          { header: tr("Term"), cell: (row) => <span className="font-medium">{row.code}</span> },
          { header: tr("Name"), cell: (row) => row.name },
          {
            header: tr("Dates"),
            cell: (row) => (
              <span className="tabular-nums">
                {row.start_date} → {row.end_exclusive}
              </span>
            ),
          },
          { header: tr("State"), cell: (row) => <Badge tone={statusTone(row.status)}>{tr(row.status)}</Badge> },
          {
            header: tr("Publication"),
            cell: (row) =>
              row.published ? (
                <Badge tone="ok">{tr("Published")}</Badge>
              ) : (
                <QuietLink href={`/admin/academic/terms/${row.id}/publication`}>{tr("Prepare review")}</QuietLink>
              ),
          },
        ]}
      />
    </>
  );
}
