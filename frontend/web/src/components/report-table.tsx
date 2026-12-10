import { Download } from "lucide-react";
import { DataTable } from "@/components/table";
import { Badge } from "@/components/ui";
import type { ReportRow } from "@/lib/types";
import { translate, type Locale } from "@/lib/i18n";

/**
 * Published report cards. Values come from the immutable publication
 * snapshot, never a live recalculation. The PDF link is served by Flask,
 * which re-checks report scope for the signed-in user on every download.
 */
export function ReportTable({ rows, showStudent, locale = "en" }: { rows: ReportRow[]; showStudent: boolean; locale?: Locale }) {
  const tr = (english: string) => translate(locale, english);
  return (
    <DataTable
      rows={rows}
      rowKey={(row) => row.id}
      empty={tr("No published report cards yet. Reports appear after the school publishes a term.")}
      columns={[
        ...(showStudent
          ? [
              {
                header: tr("Student"),
                cell: (row: ReportRow) => (
                  <span>
                    <span className="font-medium">{row.student_code}</span>{" "}
                    <span lang="km" className="text-muted">
                      {row.student_name_kh}
                    </span>
                  </span>
                ),
              },
            ]
          : []),
        { header: tr("Term"), cell: (row: ReportRow) => row.term ?? "—" },
        { header: tr("Class"), cell: (row: ReportRow) => row.section_code ?? "—" },
        { header: tr("Average"), numeric: true, cell: (row: ReportRow) => row.average ?? "—" },
        {
          header: tr("Grade"),
          cell: (row: ReportRow) => <span className="font-semibold">{row.letter_grade ?? "—"}</span>,
        },
        {
          header: tr("Rank"),
          numeric: true,
          cell: (row: ReportRow) => (row.rank ? `${row.rank} / ${row.cohort_size ?? "?"}` : "—"),
        },
        {
          header: tr("Result"),
          cell: (row: ReportRow) =>
            row.passed ? <Badge tone="ok">{tr("Passed")}</Badge> : <Badge tone="bad">{tr("Not passed")}</Badge>,
        },
        {
          header: tr("Report card"),
          cell: (row: ReportRow) => (
            <a
              href={row.pdf_href}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline"
            >
              <Download className="size-4" aria-hidden />
              {tr("PDF")}
            </a>
          ),
        },
      ]}
    />
  );
}
