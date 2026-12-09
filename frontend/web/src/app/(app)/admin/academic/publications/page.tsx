import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable } from "@/components/table";
import { Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { PublicationTermRow } from "@/lib/types";

export const metadata: Metadata = { title: "Publications" };

export default async function PublicationsPage() {
  const { rows } = await apiGet<{ rows: PublicationTermRow[] }>("/admin/academic/publications");
  return (
    <>
      <PageHeader
        title="Result publication"
        titleKh="ការផ្សព្វផ្សាយលទ្ធផល"
        description="Publishing needs an ended term, approved gradebooks and complete attendance. Review and confirmation run on the secure server pages; a published term is locked."
      />
      <DataTable
        rows={rows}
        rowKey={(row) => row.id}
        empty="No K–12 terms yet."
        columns={[
          { header: "Term", cell: (row) => <span className="font-medium">{row.code}</span> },
          { header: "Name", cell: (row) => row.name },
          {
            header: "Dates",
            cell: (row) => (
              <span className="tabular-nums">
                {row.start_date} → {row.end_exclusive}
              </span>
            ),
          },
          { header: "State", cell: (row) => <Badge tone={statusTone(row.status)}>{row.status}</Badge> },
          {
            header: "Publication",
            cell: (row) =>
              row.published ? (
                <Badge tone="ok">Published</Badge>
              ) : (
                <QuietLink href={`/admin/academic/terms/${row.id}/publication`}>Prepare review</QuietLink>
              ),
          },
        ]}
      />
    </>
  );
}
