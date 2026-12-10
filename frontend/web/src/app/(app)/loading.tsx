export default function Loading() {
  return (
    <div role="status" aria-live="polite" className="space-y-3">
      <div className="h-6 w-48 animate-pulse rounded bg-line" />
      <div className="h-24 animate-pulse rounded-lg bg-white" />
      <span className="sr-only">Loading… / កំពុងផ្ទុក…</span>
    </div>
  );
}
