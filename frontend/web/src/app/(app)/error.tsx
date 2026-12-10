"use client";

import { ErrorNote } from "@/components/ui";

export default function WorkspaceError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="space-y-4">
      <ErrorNote message="This page could not load its data. / ទំព័រនេះមិនអាចផ្ទុកទិន្នន័យបាន។" />
      <button
        type="button"
        onClick={reset}
        className="rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-navy"
      >
        Try again / ព្យាយាមម្តងទៀត
      </button>
    </div>
  );
}
