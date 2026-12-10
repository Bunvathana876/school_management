export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center px-4">
      <div className="text-center">
        <h1 className="text-lg font-semibold text-navy">Page not found / រកមិនឃើញទំព័រ</h1>
        <a href="/dashboard" className="mt-3 inline-block text-sm text-brand underline">
          Go to your workspace / ទៅកន្លែងការងាររបស់អ្នក
        </a>
      </div>
    </main>
  );
}
