import Link from "next/link";
import { Suspense } from "react";

import { FragranceList, PAGE_SIZE } from "@/components/fragrance-list";
import { SearchForm } from "@/components/search-form";
import { listFragrances } from "@/lib/api";
import { first, pageNumber } from "@/lib/params";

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
  const page = pageNumber(params.page);

  const { items, total } = await listFragrances({
    q,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });

  return (
    <>
      <SearchForm key={q} defaultValue={q} large />
      <p className="mt-8 mb-2 text-[15px] text-muted">
        {total} {total === 1 ? "fragrance" : "fragrances"}. Each shows its cheapest store,
        before shipping.
        {q && (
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
        <FragranceList
          items={items}
          total={total}
          page={page}
          pageLink={(target) => `/?${new URLSearchParams({ ...(q && { q }), page: `${target}` })}`}
        />
      )}
    </>
  );
}
