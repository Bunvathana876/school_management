import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable } from "@/components/table";
import { Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { GradebookRow } from "@/lib/types";

export const metadata: Metadata = { title: "Gradebooks" };

export default async function TeacherGradebooksPage() {
  const { rows } = await apiGet<{ rows: GradebookRow[] }>("/teacher/gradebooks");
  return (
    <>
      <PageHeader
        title="Gradebooks"
        titleKh="សៀវភៅពិន្ទុ"
        description="Score entry and submission open the secure gradebook. Submitted books go to the academic admin for review."
      />
      <DataTable
        rows={rows}
        rowKey={(row) => row.id}
        empty="You have no gradebooks assigned."
        columns={[
          { header: "Class", cell: (row) => <span className="font-medium">{row.section_code}</span> },
          {
            header: "Subject",
            cell: (row) => (
              <span>
                <span lang="km">{row.subject_name_kh}</span>
                {row.subject_name_en ? <span className="text-muted"> · {row.subject_name_en}</span> : null}
              </span>
            ),
          },
          { header: "Status", cell: (row) => <Badge tone={statusTone(row.status)}>{row.status}</Badge> },
          { header: "Open", cell: (row) => <QuietLink href={`/teacher/gradebooks/${row.id}`}>Enter scores</QuietLink> },
        ]}
      />
    </>
  );
}
