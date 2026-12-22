import Link from "next/link";
import { Suspense } from "react";

import { SearchForm } from "@/components/search-form";
import { type FragranceSummary, listFragrances } from "@/lib/api";
import { describe, money } from "@/lib/format";

const PAGE_SIZE = 24;

export default function HomePage({ searchParams }: PageProps<"/">) {
  return (
    <main>
      <h1 className="mt-12 mb-5 text-[clamp(28px,3.6vw,46px)] leading-[1.08] tracking-[-0.02em] text-balance">
        Every bottle, priced per milliliter.
      </h1>
      {/* The heading above is static and shows at once. This part waits for the search text. */}
      <Suspense fallback={<SearchForm large />}>
        <Results searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

async function Results({ searchParams }: Pick<PageProps<"/">, "searchParams">) {
  const params = await searchParams;
  const q = first(params.q)?.trim().slice(0, 100) || undefined;
  const brand = first(params.brand);
  const note = first(params.note);
  const page = Math.min(Math.max(1, Number.parseInt(first(params.page) ?? "1", 10) || 1), 1000);

  const { items, total } = await listFragrances({
    q,
    brand,
    note,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });
  const pageLink = (target: number) => ({
    query: { ...(q && { q }), ...(brand && { brand }), ...(note && { note }), page: target },
  });

  return (
    <>
      <SearchForm key={q} defaultValue={q} large />
      <p className="mt-8 mb-2 text-[15px] text-muted">
        {total} {total === 1 ? "fragrance" : "fragrances"}. Prices include shipping.
        {(q || brand || note) && (
          <>
            {" "}
            <Link href="/" className="text-ink underline">
              Show all
            </Link>
          </>
        )}
      </p>
      {items.length === 0 ? (
        <p className="border-t-2 border-ink py-8">
          Nothing matches. Check the spelling, or try only the brand.
        </p>
      ) : (
        <ul className="border-t-2 border-ink">
          {items.map((fragrance) => (
            <Row key={fragrance.slug} fragrance={fragrance} />
          ))}
        </ul>
      )}
      {total > PAGE_SIZE && (
        <nav aria-label="Pages" className="flex justify-between py-6 font-semibold">
          {page > 1 ? <Link href={pageLink(page - 1)}>Previous</Link> : <span />}
          {page * PAGE_SIZE < total && <Link href={pageLink(page + 1)}>Next</Link>}
        </nav>
      )}
    </>
  );
}

function Row({ fragrance }: { fragrance: FragranceSummary }) {
  const best = fragrance.best_price;
  return (
    <li className="border-b border-line">
      <Link
        href={`/fragrance/${fragrance.slug}`}
        className="flex min-h-20 items-center gap-4 py-3 hover:text-accent"
      >
        <span className="min-w-0 flex-1">
          <span className="block text-[19px] font-bold">{fragrance.name}</span>
          <span className="block text-[15px] text-muted">{describe(fragrance)}</span>
        </span>
        {best ? (
          <span className="text-right">
            <span className="block text-2xl font-bold">
              {money(best.price_per_ml_cents, best.currency)}
              <span className="text-[13px] font-normal text-muted"> per ml</span>
            </span>
            <span className="block text-[13px] text-muted">
              {money(best.total_cents, best.currency)} for {best.size_ml} ml
            </span>
          </span>
        ) : (
          <span className="text-[15px] text-muted">No price yet</span>
        )}
      </Link>
    </li>
  );
}

/** A URL can repeat a parameter (?q=a&q=b). Only the first one counts. */
function first(value: string | string[] | undefined): string | undefined {
  return (Array.isArray(value) ? value[0] : value) || undefined;
}
