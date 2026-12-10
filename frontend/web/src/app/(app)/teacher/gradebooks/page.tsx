import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable } from "@/components/table";
import { Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { GradebookRow } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Gradebooks") };
}

export default async function TeacherGradebooksPage() {
  const { locale, tr } = await getTranslator();
  const { rows } = await apiGet<{ rows: GradebookRow[] }>("/teacher/gradebooks");
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Gradebooks")}
        titleKh="សៀវភៅពិន្ទុ"
        description={tr("Score entry and submission open the secure gradebook. Submitted books go to the academic admin for review.")}
      />
      <DataTable
        rows={rows}
        rowKey={(row) => row.id}
        empty={tr("You have no gradebooks assigned.")}
        columns={[
          { header: tr("Class"), cell: (row) => <span className="font-medium">{row.section_code}</span> },
          {
            header: tr("Subject"),
            cell: (row) => (
              <span>
                <span lang="km">{row.subject_name_kh}</span>
                {row.subject_name_en ? <span className="text-muted"> · {row.subject_name_en}</span> : null}
              </span>
            ),
          },
          { header: tr("Status"), cell: (row) => <Badge tone={statusTone(row.status)}>{tr(row.status)}</Badge> },
          { header: tr("Open"), cell: (row) => <QuietLink href={`/teacher/gradebooks/${row.id}`}>{tr("Enter scores")}</QuietLink> },
        ]}
      />
    </>
  );
}
