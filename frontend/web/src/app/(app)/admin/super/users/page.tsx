import type { Metadata } from "next";
import { apiGet } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { ActionLink, Badge, PageHeader, QuietLink } from "@/components/ui";
import type { AccountRow, Page, Role } from "@/lib/types";

export const metadata: Metadata = { title: "User accounts" };

const ROLES: { value: Role | ""; label: string }[] = [
  { value: "", label: "All roles" },
  { value: "super_admin", label: "Super admin" },
  { value: "academic_admin", label: "Academic admin" },
  { value: "teacher", label: "Teacher" },
  { value: "student", label: "Student" },
  { value: "parent", label: "Parent" },
];

export default async function UsersPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const one = (key: string) => {
    const value = params[key];
    return typeof value === "string" ? value : "";
  };
  const query = { q: one("q"), role: one("role"), is_active: one("is_active") };
  const page = Number(one("page")) || 1;
  const search = new URLSearchParams({ ...query, page: String(page) });
  const data = await apiGet<Page<AccountRow>>(
    `/admin/super/users?${search.toString()}`,
  );

  return (
    <>
      <PageHeader
        title="User accounts"
        titleKh="គណនីអ្នកប្រើប្រាស់"
        description="Account changes need fresh confirmation, so they open the secure server form."
      >
        <ActionLink href="/admin/super/users/new">Create account</ActionLink>
      </PageHeader>

      {/* Plain GET form: filtering works without JavaScript. */}
      <form className="mb-4 flex flex-wrap items-end gap-3" action="/admin/super/users">
        <label className="text-sm">
          <span className="mb-1 block text-muted">Search</span>
          <input
            name="q"
            defaultValue={query.q}
            maxLength={100}
            placeholder="Code or name"
            className="h-9 w-56 rounded-md border border-line bg-white px-2.5 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">Role</span>
          <select
            name="role"
            defaultValue={query.role}
            className="h-9 rounded-md border border-line bg-white px-2 text-sm"
          >
            {ROLES.map((role) => (
              <option key={role.value} value={role.value}>
                {role.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">Status</span>
          <select
            name="is_active"
            defaultValue={query.is_active}
            className="h-9 rounded-md border border-line bg-white px-2 text-sm"
          >
            <option value="">Any</option>
            <option value="true">Active</option>
            <option value="false">Disabled</option>
          </select>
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
        empty="No accounts match these filters."
        columns={[
          {
            header: "Code",
            cell: (row) => <span className="font-medium">{row.user_code}</span>,
          },
          {
            header: "Name",
            cell: (row) =>
              row.full_name_kh ? (
                <span lang="km">{row.full_name_kh}</span>
              ) : (
                <span className="text-muted">No linked profile</span>
              ),
          },
          { header: "Role", cell: (row) => row.role.replace("_", " ") },
          {
            header: "Status",
            cell: (row) =>
              row.is_active ? (
                <Badge tone="ok">Active</Badge>
              ) : (
                <Badge tone="bad">Disabled</Badge>
              ),
          },
          {
            header: "MFA",
            cell: (row) =>
              row.mfa_enabled ? (
                <Badge tone="ok">Enabled</Badge>
              ) : (
                <Badge tone="neutral">Off</Badge>
              ),
          },
          {
            header: "Password",
            cell: (row) =>
              row.must_change_password ? (
                <Badge tone="warn">Reset required</Badge>
              ) : (
                <span className="text-muted">—</span>
              ),
          },
          {
            header: "Manage",
            cell: (row) => (
              <span className="flex gap-2 whitespace-nowrap">
                <QuietLink href={`/admin/super/users/${row.id}/edit`}>Edit</QuietLink>
                <QuietLink href={`/admin/super/users/${row.id}/reset-password`}>
                  Reset
                </QuietLink>
              </span>
            ),
          },
        ]}
      />
      <Pager
        page={data.page}
        pages={data.pages}
        total={data.total}
        basePath="/admin/super/users"
        query={query}
      />
    </>
  );
}
