"use client";

/** Shown when a page fails, for example because the API is down. */
export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <main className="py-12">
      <h1 className="mb-4 text-3xl">Prices did not load</h1>
      <p className="mb-6">This is a problem on our side. Try again in a moment.</p>
      <button
        type="button"
        onClick={retry}
        className="min-h-12 rounded-control bg-accent px-6 font-semibold text-on-accent"
      >
        Try again
      </button>
    </main>
  );
}
