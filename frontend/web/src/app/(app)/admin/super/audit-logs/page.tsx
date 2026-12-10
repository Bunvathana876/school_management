import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { PageHeader } from "@/components/ui";
import type { AuditRow, Page } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Security audit") };
}

/** Phnom Penh business time, matching the server-rendered viewer. */
export default async function AuditLogsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale, tr } = await getTranslator();
  const time = new Intl.DateTimeFormat(locale === "km" ? "km-KH" : "en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Phnom_Penh",
  });
  const params = await searchParams;
  const one = (key: string) => {
    const value = params[key];
    return typeof value === "string" ? value : "";
  };
  const query = {
    actor: one("actor"),
    action: one("action"),
    date_from: one("date_from"),
    date_to: one("date_to"),
  };
  const page = Number(one("page")) || 1;
  const search = new URLSearchParams({ ...query, page: String(page) });
  const data = await apiGet<Page<AuditRow>>(
    `/admin/super/audit-logs?${search.toString()}`,
  );

  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Security audit")}
        titleKh="កំណត់ហេតុសុវត្ថិភាព"
        description={tr("Recorded by the server in the same transaction as each change. Payloads are redacted; entries are never editable.")}
      />

      <form
        className="mb-4 flex flex-wrap items-end gap-3"
        action="/admin/super/audit-logs"
      >
        <label className="text-sm">
          <span className="mb-1 block text-muted">{tr("Actor code")}</span>
          <input
            name="actor"
            defaultValue={query.actor}
            maxLength={40}
            className="h-9 w-40 rounded-md border border-line bg-white px-2.5 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">{tr("Action")}</span>
          <input
            name="action"
            defaultValue={query.action}
            maxLength={64}
            placeholder="LOGIN_SUCCESS"
            className="h-9 w-48 rounded-md border border-line bg-white px-2.5 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">{tr("From")}</span>
          <input
            type="date"
            name="date_from"
            defaultValue={query.date_from}
            className="h-9 rounded-md border border-line bg-white px-2 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">{tr("To")}</span>
          <input
            type="date"
            name="date_to"
            defaultValue={query.date_to}
            className="h-9 rounded-md border border-line bg-white px-2 text-sm"
          />
        </label>
        <button
          type="submit"
          className="h-9 rounded-md bg-navy px-3 text-sm font-medium text-white"
        >
          {tr("Apply")}
        </button>
      </form>

      <DataTable
        rows={data.rows}
        rowKey={(row) => row.id}
        empty={tr("No audit entries match these filters.")}
        columns={[
          {
            header: tr("When"),
            cell: (row) => (
              <span className="whitespace-nowrap tabular-nums">
                {time.format(new Date(row.created_at))}
              </span>
            ),
          },
          { header: tr("Actor"), cell: (row) => row.actor_code ?? tr("system") },
          {
            header: tr("Action"),
            cell: (row) => <span className="font-medium">{row.action}</span>,
          },
          {
            header: tr("Target"),
            cell: (row) =>
              row.target_table
                ? `${row.target_table}${row.target_id ? ` #${row.target_id}` : ""}`
                : "—",
          },
          {
            header: tr("Reason"),
            cell: (row) => <span className="text-muted">{row.reason ?? "—"}</span>,
          },
        ]}
      />
      <Pager
        locale={locale}
        page={data.page}
        pages={data.pages}
        total={data.total}
        basePath="/admin/super/audit-logs"
        query={query}
      />
    </>
  );
}
