import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ApiError, apiGetRaw } from "@/lib/api";
import { DataTable, Pager } from "@/components/table";
import { ActionLink, Badge, PageHeader, QuietLink, statusTone } from "@/components/ui";
import type { ResourcePage } from "@/lib/types";

/** Catalogs the JSON layer exposes; anything else is not a directory. */
const RESOURCES = new Set([
  "years",
  "terms",
  "grades",
  "curricula",
  "subjects",
  "classrooms",
  "classes",
]);

const HEADERS: Record<string, string> = {
  code: "Code",
  room_code: "Room",
  name: "Name",
  name_kh: "Khmer name",
  name_en: "English name",
  label: "Label",
  building: "Building",
  capacity: "Capacity",
  status: "Status",
  is_active: "Status",
  is_current: "Current",
  start_date: "First date",
  end_exclusive: "Ends before",
  effective_date: "Effective",
  education_level: "Level",
  ordinal: "Order",
  stream: "Stream",
  curriculum_version: "Version",
  program_type: "Program",
  academic_year_id: "Year",
  term_id: "Term",
  curriculum_id: "Curriculum",
  grade_level_id: "Grade",
  homeroom_teacher_id: "Homeroom",
  default_room_id: "Room",
  max_students: "Capacity",
};

const NUMERIC = new Set(["capacity", "ordinal", "max_students", "curriculum_version"]);
const KHMER = new Set(["name_kh"]);
const LABELS: Record<string, string> = {
  academic_year_id: "academic_year_label",
  grade_level_id: "grade_level_label",
  term_id: "term_label",
  curriculum_id: "curriculum_label",
  homeroom_teacher_id: "homeroom_teacher_label",
  default_room_id: "default_room_label",
};

export async function generateMetadata({
  params,
}: {
  params: Promise<{ resource: string }>;
}): Promise<Metadata> {
  const { resource } = await params;
  return { title: resource.charAt(0).toUpperCase() + resource.slice(1) };
}

export default async function ResourcePageView({
  params,
  searchParams,
}: {
  params: Promise<{ resource: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { resource } = await params;
  if (!RESOURCES.has(resource)) notFound();

  const query = await searchParams;
  const q = typeof query.q === "string" ? query.q : "";
  const page = Number(typeof query.page === "string" ? query.page : "") || 1;

  let data: ResourcePage;
  try {
    data = await apiGetRaw<ResourcePage>(
      `/admin/academic/resources/${resource}?${new URLSearchParams({
        q,
        page: String(page),
      })}`,
    );
  } catch (error) {
    // Flask refuses unknown or unauthorized catalogs; don't claim they exist.
    if (error instanceof ApiError && (error.status === 403 || error.status === 400)) {
      notFound();
    }
    throw error;
  }

  const value = (row: Record<string, unknown>, field: string) => {
    const raw = row[field];
    if (raw === null || raw === undefined || raw === "") {
      return <span className="text-muted">—</span>;
    }
    const label = LABELS[field] && row[LABELS[field]];
    if (label) {
      return <span lang={field === "homeroom_teacher_id" ? "km" : undefined}>{String(label)}</span>;
    }
    if (typeof raw === "boolean") {
      return raw ? <Badge tone="ok">Yes</Badge> : <Badge tone="neutral">No</Badge>;
    }
    if (field === "status") {
      return <Badge tone={statusTone(String(raw))}>{String(raw)}</Badge>;
    }
    if (KHMER.has(field)) {
      return <span lang="km">{String(raw)}</span>;
    }
    return String(raw);
  };

  return (
    <>
      <PageHeader
        title={data.title}
        description="Creating and editing records opens the original validated server form."
      >
        <ActionLink href={`/admin/academic/${resource}/new`}>Add record</ActionLink>
      </PageHeader>

      <form
        className="mb-4 flex items-end gap-3"
        action={`/admin/academic/resources/${resource}`}
      >
        <label className="text-sm">
          <span className="mb-1 block text-muted">Search</span>
          <input
            name="q"
            defaultValue={q}
            maxLength={100}
            className="h-9 w-64 rounded-md border border-line bg-white px-2.5 text-sm"
          />
        </label>
        <button
          type="submit"
          className="h-9 rounded-md bg-navy px-3 text-sm font-medium text-white"
        >
          Search
        </button>
      </form>

      <DataTable
        rows={data.rows}
        rowKey={(row) => String(row.id)}
        empty={`No ${data.title.toLowerCase()} recorded yet.`}
        columns={[
          ...data.fields.map((field) => ({
            header: HEADERS[field] ?? field.replace(/_/g, " "),
            numeric: NUMERIC.has(field),
            cell: (row: Record<string, unknown>) => value(row, field),
          })),
          {
            header: "Manage",
            cell: (row: Record<string, unknown>) => (
              <QuietLink href={`/admin/academic/${resource}/${row.id}/edit`}>
                Edit
              </QuietLink>
            ),
          },
        ]}
      />
      <Pager
        page={data.page}
        pages={data.pages}
        total={data.total}
        basePath={`/admin/academic/resources/${resource}`}
        query={{ q }}
      />
    </>
  );
}
