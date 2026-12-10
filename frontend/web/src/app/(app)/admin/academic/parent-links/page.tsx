import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { ActionLink, Badge, PageHeader, statusTone } from "@/components/ui";
import type { Page, ParentLinkRow } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Parent links") };
}

export default async function ParentLinksPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale, tr } = await getTranslator();
  const query = await searchParams;
  const page = Number(typeof query.page === "string" ? query.page : "") || 1;
  const data = await apiGet<Page<ParentLinkRow>>(`/admin/academic/parent-links?page=${page}`);
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Guardian authority")}
        titleKh="សិទ្ធិអាណាព្យាបាល"
        description={tr("A guardian sees a child only after a verified link. Granting or revoking access requires fresh confirmation.")}
      >
        <ActionLink href="/admin/academic/parent-links/new">{tr("Link a guardian")}</ActionLink>
      </PageHeader>
      <DataTable
        rows={data.rows}
        rowKey={(row) => row.id}
        empty={tr("No guardian links yet.")}
        columns={[
          { header: tr("Guardian"), cell: (row) => <span className="font-medium">{row.guardian_code}</span> },
          { header: tr("Student"), cell: (row) => row.student_code },
          {
            header: tr("Relationship"),
            cell: (row) => (
              <span>
                <span lang="km">{row.relationship_kh}</span>
                {row.relationship_en ? <span className="text-muted"> · {row.relationship_en}</span> : null}
              </span>
            ),
          },
          { header: tr("Status"), cell: (row) => <Badge tone={statusTone(row.status)}>{tr(row.status)}</Badge> },
        ]}
      />
      <Pager locale={locale} page={data.page} pages={data.pages} total={data.total} basePath="/admin/academic/parent-links" />
    </>
  );
}
