import { Users } from "lucide-react";
import type { PortalChild } from "@/lib/types";
import { translate, type Locale } from "@/lib/i18n";

/**
 * Child switcher for guardians.
 *
 * Plain links, so it works without JavaScript. The id is only a request; the
 * server re-checks verified guardian authority and refuses anything else, so
 * a tampered id cannot reveal another family's child.
 */
export function ChildSwitcher({
  students,
  selected,
  basePath,
  locale = "en",
}: {
  students: PortalChild[];
  selected: number | null;
  basePath: string;
  locale?: Locale;
}) {
  if (students.length < 2) return null;
  return (
    <nav
      aria-label={translate(locale, "Select a child")}
      className="mb-5 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-white p-2"
    >
      <span className="flex items-center gap-1.5 px-1 text-xs font-medium tracking-wide text-muted uppercase">
        <Users className="size-4" aria-hidden />
        {translate(locale, "Child")}
      </span>
      {students.map((child) => {
        const isSelected = child.id === selected;
        return (
          <a
            key={child.id}
            href={`${basePath}?student_id=${child.id}`}
            aria-current={isSelected ? "true" : undefined}
            className={`rounded-md px-3 py-1.5 text-sm ${
              isSelected
                ? "bg-brand font-medium text-white"
                : "border border-line text-navy hover:bg-shell"
            }`}
          >
            <span lang="km">{child.full_name_kh}</span>
            <span className={isSelected ? "text-white/70" : "text-muted"}>
              {" "}
              · {child.student_code}
            </span>
          </a>
        );
      })}
    </nav>
  );
}
