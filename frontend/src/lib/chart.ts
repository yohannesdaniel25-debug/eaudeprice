import type { PriceHistory } from "./api";

type Point = PriceHistory["points"][number];

/** A stretch of time with one price. Times are milliseconds. */
export type Step = { from: number; to: number; cents: number };

/** Turns points into flat stretches. Times when nobody had stock are left out. */
export function toSteps(points: Point[], now: number): Step[] {
  return points.flatMap((point, i) => {
    if (point.total_cents === null) return [];
    const next = points[i + 1];
    return [
      {
        from: Date.parse(point.at),
        to: next ? Date.parse(next.at) : now,
        cents: point.total_cents,
      },
    ];
  });
}

/** Round grid values that cover the prices, such as $80, $90 and $100. */
export function gridValues(steps: Step[]): number[] {
  const prices = steps.map((step) => step.cents);
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  // A nearly flat line still gets a scale of a few dollars, so small moves do not look huge.
  const rough = Math.max(high - low, high * 0.1, 200) / 3;
  const power = 10 ** Math.floor(Math.log10(rough));
  const size = [1, 2, 5, 10].map((n) => n * power).find((n) => n >= rough)!;
  const first = Math.floor(low / size);
  const last = Math.ceil(high / size);
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * size);
}
