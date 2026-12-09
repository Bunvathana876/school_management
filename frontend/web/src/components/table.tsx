import type { ReactNode } from "react";

/** Readable data table. Scrolls horizontally on phones instead of squashing. */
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
      <p className="rounded-lg border border-dashed border-line bg-white px-4 py-8 text-center text-sm text-muted">
        {empty}
      </p>
    );
  }
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-white">
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-line bg-shell/60 text-left">
            {columns.map((column) => (
              <th
                key={column.header}
                scope="col"
                className={`px-4 py-2.5 font-semibold whitespace-nowrap text-navy ${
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
            <tr key={rowKey(row)} className="border-b border-line last:border-0">
              {columns.map((column) => (
                <td
                  key={column.header}
                  className={`px-4 py-2.5 align-middle ${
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
  );
}

/** Server-rendered pager using plain links, so it works without JavaScript. */
export function Pager({
  page,
  pages,
  total,
  basePath,
  query = {},
}: {
  page: number;
  pages: number;
  total: number;
  basePath: string;
  query?: Record<string, string>;
}) {
  if (pages <= 1) {
    return <p className="mt-3 text-sm text-muted">{total} records</p>;
  }
  const link = (target: number) => {
    const params = new URLSearchParams({ ...query, page: String(target) });
    return `${basePath}?${params.toString()}`;
  };
  return (
    <nav
      className="mt-3 flex items-center justify-between text-sm"
      aria-label="Pagination"
    >
      <span className="text-muted">
        Page {page} of {pages} · {total} records
      </span>
      <span className="flex gap-2">
        {page > 1 ? (
          <a className="rounded border border-line px-2 py-1" href={link(page - 1)}>
            Previous
          </a>
        ) : null}
        {page < pages ? (
          <a className="rounded border border-line px-2 py-1" href={link(page + 1)}>
            Next
          </a>
        ) : null}
      </span>
    </nav>
  );
}
