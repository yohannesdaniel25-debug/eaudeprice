"use client";

import { useRouter } from "next/navigation";
import { useOptimistic, useTransition } from "react";

export type SizeOption = { key: string; label: string };
export type SizeSection = { title: string; options: SizeOption[] };

type Props = { path: string; sections: SizeSection[]; selected: string };

/** The browser's own menu, so it works with a keyboard and opens as a wheel or list on phones. */
export function SizeSelect({ path, sections, selected }: Props) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  // Shows the choice at once, while the server still prepares the table for it.
  const [shown, setShown] = useOptimistic(selected);

  function choose(key: string) {
    startTransition(() => {
      setShown(key);
      // Replace, so that Back returns to the search and not to every size looked at.
      router.replace(`${path}?size=${encodeURIComponent(key)}`, { scroll: false });
    });
  }

  return (
    <form action={path} aria-busy={pending} className="flex items-center gap-3 max-md:w-full">
      <label htmlFor="size" className="font-semibold">
        Size
      </label>
      <span className="relative max-md:flex-1">
        <select
          id="size"
          name="size"
          value={shown}
          onChange={(event) => choose(event.target.value)}
          className="h-11 w-full appearance-none rounded-control border border-muted bg-surface pr-11 pl-4 text-base text-ink md:min-w-64"
        >
          {sections.map(({ title, options }) => (
            <optgroup key={title} label={title}>
              {options.map(({ key, label }) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
        <svg
          aria-hidden
          viewBox="0 0 24 24"
          className="pointer-events-none absolute top-3 right-3 size-5 fill-none stroke-current stroke-2"
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </span>
      {/* Without JavaScript, this button sends the form. */}
      <noscript>
        <button type="submit" className="h-11 border border-muted px-4 font-semibold">
          Show
        </button>
      </noscript>
    </form>
  );
}
