/** A plain form. The browser itself turns it into /?q=..., so it works without JavaScript. */
export function SearchForm({ defaultValue, large }: { defaultValue?: string; large?: boolean }) {
  return (
    <form
      action="/"
      role="search"
      className={`flex w-full rounded-control bg-surface ${
        large ? "border-2 border-ink" : "border border-muted"
      }`}
    >
      <label className="flex min-w-0 flex-1">
        <span className="sr-only">Search fragrances</span>
        <input
          name="q"
          type="search"
          maxLength={100}
          defaultValue={defaultValue}
          placeholder="Name or brand"
          className={`w-full min-w-0 px-4 placeholder:text-muted ${
            large ? "h-15 text-xl" : "h-11 text-base"
          }`}
        />
      </label>
      <button
        type="submit"
        className={`px-5 font-semibold ${large ? "bg-accent text-on-accent" : "text-ink"}`}
      >
        Search
      </button>
    </form>
  );
}
