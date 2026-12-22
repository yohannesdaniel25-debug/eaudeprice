import Link from "next/link";
import { Suspense } from "react";

import { SearchForm } from "@/components/search-form";
import { type FragranceSummary, listFragrances } from "@/lib/api";
import { money } from "@/lib/format";

const PAGE_SIZE = 24;

export default function HomePage({ searchParams }: PageProps<"/">) {
  return (
    <main>
      <h1 className="mt-12 mb-5 text-[clamp(28px,3.6vw,46px)] leading-[1.08] tracking-[-0.02em] text-balance">
        Every bottle at its cheapest price.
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
        {total} {total === 1 ? "fragrance" : "fragrances"}. Each shows its cheapest store, with shipping
        included.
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
        <>
          <div aria-hidden="true" className={`hidden h-11 text-[15px] font-semibold ${COLUMNS}`}>
            <span>Fragrance</span>
            <span>Size</span>
            <span>Sold by</span>
            <span className="text-right">Price</span>
          </div>
          <ul className="border-t-2 border-ink">
            {items.map((fragrance) => (
              <Row key={fragrance.slug} fragrance={fragrance} />
            ))}
          </ul>
        </>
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

const COLUMNS = "md:grid md:grid-cols-[46fr_16fr_20fr_18fr] md:items-center md:gap-3";

/** Only what helps you choose. Notes and the other sizes are on the fragrance page. */
function Row({ fragrance }: { fragrance: FragranceSummary }) {
  const best = fragrance.best_price;
  return (
    <li className="border-b border-line">
      <Link
        href={`/fragrance/${fragrance.slug}`}
        className={`flex min-h-22 items-center gap-4 py-3 hover:text-accent ${COLUMNS}`}
      >
        <span className="min-w-0 flex-1">
          <span className="block text-lg font-bold md:text-xl">{fragrance.name}</span>
          <span className="block text-[15px] text-muted">{fragrance.brand.name}</span>
          {best && (
            <span className="block text-[15px] md:hidden">
              {best.size_ml} ml at {best.retailer}
            </span>
          )}
        </span>
        {best ? (
          <>
            <span className="hidden text-[17px] md:block">{best.size_ml} ml</span>
            <span className="hidden text-[17px] md:block">{best.retailer}</span>
            <span className="text-right text-2xl font-bold md:text-[28px]">
              {money(best.total_cents, best.currency)}
            </span>
          </>
        ) : (
          <span className="text-right text-[15px] text-muted md:col-span-3">No price yet</span>
        )}
      </Link>
    </li>
  );
}

/** A URL can repeat a parameter (?q=a&q=b). Only the first one counts. */
function first(value: string | string[] | undefined): string | undefined {
  return (Array.isArray(value) ? value[0] : value) || undefined;
}
