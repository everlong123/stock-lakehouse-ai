import type { CSSProperties } from "react";

export const tooltipStyle: CSSProperties = {
  background: "hsl(var(--elevated))",
  color: "hsl(var(--ink))",
  border: "1px solid hsl(var(--hairline))",
  borderRadius: 8,
  fontSize: 13,
  padding: "8px 12px",
  boxShadow: "var(--shadow-md)",
  maxWidth: "min(300px, 75vw)",
  whiteSpace: "normal",
};

const numbers = new Intl.NumberFormat("en-US", { maximumSignificantDigits: 6 });
const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumSignificantDigits: 4 });

export function axisNumber(value: number) {
  return (Math.abs(value) >= 1_000_000 ? compact : numbers).format(value);
}

export const axisStyle = {
  stroke: "hsl(var(--muted))",
  fontSize: 12,
  tickLine: false,
  axisLine: false,
  tickMargin: 6,
};
