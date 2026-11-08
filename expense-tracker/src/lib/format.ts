const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const compactCurrency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 1,
});

export const formatCurrency = (n: number) => currency.format(n);
export const formatCompactCurrency = (n: number) =>
  Math.abs(n) < 1000 ? currency.format(Math.round(n)).replace(/\.00$/, "") : compactCurrency.format(n);

/** Parse a YYYY-MM-DD string as a local calendar date (avoids UTC off-by-one). */
export function parseISODate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, (m ?? 1) - 1, d ?? 1);
}

export function toISODate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export const todayISO = () => toISODate(new Date());

// Constructing a formatter per call (toLocaleDateString) costs ~0.1 ms; reuse one instance.
const dateFormat = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" });

export function formatDate(iso: string): string {
  return dateFormat.format(parseISODate(iso));
}

export function monthKey(iso: string) {
  return iso.slice(0, 7); // YYYY-MM
}

export function formatMonth(key: string, style: "short" | "long" = "short") {
  const [y, m] = key.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-US", {
    month: style,
    year: style === "long" ? "numeric" : "2-digit",
  });
}
