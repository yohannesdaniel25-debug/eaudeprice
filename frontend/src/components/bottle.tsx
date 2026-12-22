/** A simple drawing, used until there are licensed product photos. */
export function Bottle({ className }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 88 160" className={className}>
      <rect x="10" y="66" width="68" height="86" fill="var(--liquid)" />
      <g fill="none" stroke="var(--ink)" strokeWidth="1.5">
        <rect x="6" y="42" width="76" height="114" rx="4" />
        <rect x="34" y="34" width="20" height="8" />
        <rect x="27" y="4" width="34" height="30" />
        <path d="M10 66H78" />
      </g>
    </svg>
  );
}
