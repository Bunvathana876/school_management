import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { PageHeader } from "@/components/ui";
import type { AuditRow, Page } from "@/lib/types";

export const metadata: Metadata = { title: "Security audit" };

/** Phnom Penh business time, matching the server-rendered viewer. */
const TIME = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Asia/Phnom_Penh",
});

export default async function AuditLogsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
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
        title="Security audit"
        titleKh="កំណត់ហេតុសុវត្ថិភាព"
        description="Recorded by the server in the same transaction as each change. Payloads are redacted; entries are never editable."
      />

      <form
        className="mb-4 flex flex-wrap items-end gap-3"
        action="/admin/super/audit-logs"
      >
        <label className="text-sm">
          <span className="mb-1 block text-muted">Actor code</span>
          <input
            name="actor"
            defaultValue={query.actor}
            maxLength={40}
            className="h-9 w-40 rounded-md border border-line bg-white px-2.5 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">Action</span>
          <input
            name="action"
            defaultValue={query.action}
            maxLength={64}
            placeholder="LOGIN_SUCCESS"
            className="h-9 w-48 rounded-md border border-line bg-white px-2.5 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">From</span>
          <input
            type="date"
            name="date_from"
            defaultValue={query.date_from}
            className="h-9 rounded-md border border-line bg-white px-2 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">To</span>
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
          Apply
        </button>
      </form>

      <DataTable
        rows={data.rows}
        rowKey={(row) => row.id}
        empty="No audit entries match these filters."
        columns={[
          {
            header: "When",
            cell: (row) => (
              <span className="whitespace-nowrap tabular-nums">
                {TIME.format(new Date(row.created_at))}
              </span>
            ),
          },
          { header: "Actor", cell: (row) => row.actor_code ?? "system" },
          {
            header: "Action",
            cell: (row) => <span className="font-medium">{row.action}</span>,
          },
          {
            header: "Target",
            cell: (row) =>
              row.target_table
                ? `${row.target_table}${row.target_id ? ` #${row.target_id}` : ""}`
                : "—",
          },
          {
            header: "Reason",
            cell: (row) => <span className="text-muted">{row.reason ?? "—"}</span>,
          },
        ]}
      />
      <Pager
        page={data.page}
        pages={data.pages}
        total={data.total}
        basePath="/admin/super/audit-logs"
        query={query}
      />
    </>
  );
}
