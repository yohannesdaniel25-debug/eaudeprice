import Link from "next/link";

export default function NotFound() {
  return (
    <main className="py-12">
      <h1 className="mb-4 text-3xl">We could not find that page</h1>
      <Link href="/" className="underline">
        Search all fragrances
      </Link>
    </main>
  );
}
