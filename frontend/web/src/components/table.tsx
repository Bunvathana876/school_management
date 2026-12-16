import type { ReactNode } from "react";
import { translate, type Locale } from "@/lib/i18n";

/** The same records render as labeled cards on phones and a table on larger screens. */
export function DataTable<T>({
  columns,
  rows,
  rowKey,
  empty,
}: {
  columns: { header: string; cell: (row: T) => ReactNode; numeric?: boolean }[];
  rows: T[];
  rowKey: (row: T) => string | number;
  empty: string;
}) {
  if (rows.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-line bg-white px-5 py-10 text-center text-sm text-muted">
        {empty}
      </p>
    );
  }
  return (
    <>
      <ul className="space-y-3 md:hidden">
        {rows.map((row) => (
          <li key={rowKey(row)} className="rounded-xl border border-line bg-white px-4 py-2 shadow-sm">
            <dl className="divide-y divide-line text-sm">
              {columns.map((column) => (
                <div key={column.header} className="flex items-start justify-between gap-4 py-2.5">
                  <dt className="w-2/5 shrink-0 text-muted">{column.header}</dt>
                  <dd
                    className={`min-w-0 text-right font-medium break-words text-navy ${column.numeric ? "tabular-nums" : ""}`}
                  >
                    {column.cell(row)}
                  </dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
      <div className="hidden overflow-x-auto rounded-xl border border-line bg-white shadow-sm md:block">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-line bg-shell/70 text-left">
              {columns.map((column) => (
                <th
                  key={column.header}
                  scope="col"
                  className={`px-5 py-3 font-semibold whitespace-nowrap text-navy ${
                    column.numeric ? "text-right" : ""
                  }`}
                >
                  {column.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={rowKey(row)} className="border-b border-line transition-colors last:border-0 hover:bg-shell/40">
                {columns.map((column) => (
                  <td
                    key={column.header}
                    className={`px-5 py-3.5 align-middle ${
                      column.numeric ? "text-right tabular-nums" : ""
                    }`}
                  >
                    {column.cell(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** Server-rendered pager using plain links, so it works without JavaScript. */
export function Pager({
  page,
  pages,
  total,
  basePath,
  query = {},
  locale = "en",
}: {
  page: number;
  pages: number;
  total: number;
  basePath: string;
  query?: Record<string, string>;
  locale?: Locale;
}) {
  if (pages <= 1) {
    return <p className="mt-4 text-sm text-muted">{total} {translate(locale, "records")}</p>;
  }
  const link = (target: number) => {
    const params = new URLSearchParams({ ...query, page: String(target) });
    return `${basePath}?${params.toString()}`;
  };
  return (
    <nav
      className="mt-4 flex flex-col items-start justify-between gap-3 text-sm sm:flex-row sm:items-center"
      aria-label={translate(locale, "Pagination")}
    >
      <span className="text-muted">
        {translate(locale, "Page")} {page} / {pages} · {total} {translate(locale, "records")}
      </span>
      <span className="flex gap-2">
        {page > 1 ? (
          <a className="inline-flex min-h-11 items-center rounded-lg border border-line bg-white px-4 font-medium text-navy hover:bg-shell" href={link(page - 1)}>
            {translate(locale, "Previous")}
          </a>
        ) : null}
        {page < pages ? (
          <a className="inline-flex min-h-11 items-center rounded-lg border border-line bg-white px-4 font-medium text-navy hover:bg-shell" href={link(page + 1)}>
            {translate(locale, "Next")}
          </a>
        ) : null}
      </span>
    </nav>
  );
}
