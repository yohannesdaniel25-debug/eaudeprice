"use client";

import { type PointerEvent, useState } from "react";

import { gridValues, type Step } from "@/lib/chart";
import { money } from "@/lib/format";

const DAY = 24 * 60 * 60 * 1000;

type Props = { steps: Step[]; currency: string; now: number; days: number };

/** The lowest price over time. It moves in steps, because a price holds until it changes. */
export function PriceChart({ steps, currency, now, days }: Props) {
  const [hovered, setHovered] = useState<number | null>(null);

  const start = now - days * DAY;
  const grid = gridValues(steps);
  const bottom = grid[0];
  const top = grid[grid.length - 1];
  // Positions are percentages, so the graph fits any width without measuring the screen.
  const x = (time: number) => ((time - start) / (now - start)) * 100;
  // The lines leave room above and below for the labels.
  const y = (cents: number) => 90 - ((cents - bottom) / (top - bottom)) * 80;

  const last = steps[steps.length - 1];
  const today = last.to === now ? last : null;
  // After a price drop the line comes from above, so the label goes below it.
  const dropped = steps.length > 1 && steps[steps.length - 2].cents > last.cents;
  const lowest = steps.reduce((a, b) => (b.cents < a.cents ? b : a));
  const hoveredStep = steps.find((s) => hovered !== null && s.from <= hovered && hovered <= s.to);

  function followPointer(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
    setHovered(start + share * (now - start));
  }

  return (
    <div className="pl-14 text-[13px]">
      <div
        aria-hidden="true"
        className="relative h-[230px] touch-pan-y"
        onPointerMove={followPointer}
        onPointerDown={followPointer}
        onPointerLeave={() => setHovered(null)}
      >
        {grid.map((cents) => (
          <div
            key={cents}
            className="absolute inset-x-0 border-t border-line"
            style={{ top: `${y(cents)}%` }}
          >
            <span className="absolute -left-14 -translate-y-1/2 text-muted">
              {wholeMoney(cents, currency)}
            </span>
          </div>
        ))}
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="absolute inset-0 size-full overflow-visible"
        >
          <path
            d={linePath(steps, x, y)}
            fill="none"
            stroke="var(--accent)"
            strokeWidth="2"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        {hoveredStep && hovered !== null ? (
          <>
            <div
              className="absolute inset-y-0 border-l border-muted"
              style={{ left: `${x(hovered)}%` }}
            />
            <Dot left={x(hovered)} top={y(hoveredStep.cents)} />
            <Label left={x(hovered)} top={-4}>
              <b>{money(hoveredStep.cents, currency)}</b> {shortDate(hovered)}
            </Label>
          </>
        ) : (
          <>
            {lowest.cents !== today?.cents && (
              <>
                <Dot left={x(lowest.from)} top={y(lowest.cents)} />
                {/* Nothing is lower than the lowest price, so there is always room below. */}
                <Label left={x(lowest.from)} top={y(lowest.cents) + 3}>
                  Low {money(lowest.cents, currency)}, {shortDate(lowest.from)}
                </Label>
              </>
            )}
            {today && (
              <>
                <Dot left={100} top={y(today.cents)} />
                <Label left={100} top={y(today.cents) + (dropped ? 3 : -13)}>
                  <b>Today {money(today.cents, currency)}</b>
                </Label>
              </>
            )}
          </>
        )}
      </div>
      <div aria-hidden="true" className="mt-2 flex justify-between text-muted">
        {[0, 1, 2, 3].map((i) => (
          <span key={i}>{shortDate(start + (i / 3) * (now - start))}</span>
        ))}
      </div>
      <details className="mt-3">
        <summary className="w-fit cursor-pointer py-2 text-muted">Show as a table</summary>
        <table className="mt-1 text-left">
          <thead>
            <tr className="*:pr-8 *:font-semibold">
              <th scope="col">From</th>
              <th scope="col">Until</th>
              <th scope="col">Lowest price</th>
            </tr>
          </thead>
          <tbody>
            {steps.map((step) => (
              <tr key={step.from} className="*:pr-8">
                <td>{shortDate(step.from)}</td>
                <td>{step.to === now ? "Today" : shortDate(step.to)}</td>
                <td>{money(step.cents, currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

function linePath(steps: Step[], x: (n: number) => number, y: (n: number) => number): string {
  return steps
    .map((step, i) => {
      // A gap in time means nobody had stock, so lift the pen instead of joining the lines.
      const joined = i > 0 && steps[i - 1].to === step.from;
      return `${joined ? "L" : "M"}${x(step.from)} ${y(step.cents)}H${x(step.to)}`;
    })
    .join("");
}

function Dot({ left, top }: { left: number; top: number }) {
  return (
    <div
      className="absolute size-3 -translate-1/2 rounded-full border-2 border-bg bg-accent"
      style={{ left: `${left}%`, top: `${top}%` }}
    />
  );
}

/** Slides from left aligned to right aligned across the graph, so it never sticks out. */
function Label({ left, top, children }: { left: number; top: number; children: React.ReactNode }) {
  return (
    <div
      className="absolute bg-bg px-1 whitespace-nowrap"
      style={{ left: `${left}%`, top: `${top}%`, transform: `translateX(-${left}%)` }}
    >
      {children}
    </div>
  );
}

function wholeMoney(cents: number, currency: string): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(cents / 100);
}

// A fixed time zone, so the server and the browser always write the same date.
const DATE = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

function shortDate(time: number): string {
  return DATE.format(time);
}
