import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { FragranceList, PAGE_SIZE } from "@/components/fragrance-list";
import { SearchForm } from "@/components/search-form";
import { listFragrances } from "@/lib/api";
import { pageNumber } from "@/lib/params";

type Props = PageProps<"/brand/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { items } = await listFragrances({ brand: (await params).slug, limit: 1 });
  if (items.length === 0) return { title: "Brand not found" };
  const { name } = items[0].brand;
  return { title: `${name} fragrances`, description: `Compare prices for fragrances by ${name}.` };
}

export default function BrandPage(props: Props) {
  return (
    <main>
      <Suspense fallback={<p className="py-12 text-muted">Loading fragrances</p>}>
        <Brand {...props} />
      </Suspense>
    </main>
  );
}

async function Brand({ params, searchParams }: Props) {
  const [{ slug }, query] = await Promise.all([params, searchParams]);
  const page = pageNumber(query.page);
  const { items, total } = await listFragrances({
    brand: slug,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });
  if (items.length === 0) notFound();

  return (
    <>
      <h1 className="mt-12 mb-5 text-[clamp(36px,5.4vw,72px)] leading-none tracking-[-0.03em] wrap-anywhere">
        {items[0].brand.name}
      </h1>
      <SearchForm />
      <p className="mt-8 mb-2 text-[15px] text-muted">
        {total} {total === 1 ? "fragrance" : "fragrances"}. Each shows its cheapest store, before
        shipping.
      </p>
      <FragranceList
        items={items}
        total={total}
        page={page}
        pageLink={(target) => `/brand/${slug}?page=${target}`}
      />
    </>
  );
}
