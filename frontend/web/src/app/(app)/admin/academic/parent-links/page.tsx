import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { ActionLink, Badge, PageHeader, statusTone } from "@/components/ui";
import type { Page, ParentLinkRow } from "@/lib/types";

export const metadata: Metadata = { title: "Parent links" };

export default async function ParentLinksPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const query = await searchParams;
  const page = Number(typeof query.page === "string" ? query.page : "") || 1;
  const data = await apiGet<Page<ParentLinkRow>>(`/admin/academic/parent-links?page=${page}`);
  return (
    <>
      <PageHeader
        title="Guardian authority"
        titleKh="សិទ្ធិអាណាព្យាបាល"
        description="A guardian sees a child only after a verified link. Granting or revoking access requires fresh confirmation."
      >
        <ActionLink href="/admin/academic/parent-links/new">Link a guardian</ActionLink>
      </PageHeader>
      <DataTable
        rows={data.rows}
        rowKey={(row) => row.id}
        empty="No guardian links yet."
        columns={[
          { header: "Guardian", cell: (row) => <span className="font-medium">{row.guardian_code}</span> },
          { header: "Student", cell: (row) => row.student_code },
          {
            header: "Relationship",
            cell: (row) => (
              <span>
                <span lang="km">{row.relationship_kh}</span>
                {row.relationship_en ? <span className="text-muted"> · {row.relationship_en}</span> : null}
              </span>
            ),
          },
          { header: "Status", cell: (row) => <Badge tone={statusTone(row.status)}>{row.status}</Badge> },
        ]}
      />
      <Pager page={data.page} pages={data.pages} total={data.total} basePath="/admin/academic/parent-links" />
    </>
  );
}
