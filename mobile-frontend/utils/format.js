// Formatting helpers shared by the mobile screens. They mirror
// web-frontend/src/utils/format.ts so both clients print figures the same way.

export const formatCurrency = (value, currency = "USD") => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "N/A";
  const sign = n < 0 ? "-" : "";
  const symbol = currency === "EUR" ? "€" : currency === "GBP" ? "£" : "$";
  return `${sign}${symbol}${Math.abs(n).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
};

// Signed currency, e.g. "+$15.00" / "-$3.20".
export const formatSignedCurrency = (value) => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "N/A";
  return `${n >= 0 ? "+" : "-"}${formatCurrency(Math.abs(n))}`;
};

// A fraction (0.12) as a percentage ("12.00%"); "N/A" when not measured.
export const formatPercentage = (value, decimals = 2) => {
  if (value == null || !Number.isFinite(Number(value))) return "N/A";
  return `${(Number(value) * 100).toFixed(decimals)}%`;
};

// A plain number with fixed decimals; "N/A" when not measured.
export const numOrNA = (value, decimals = 2) =>
  value == null || !Number.isFinite(Number(value))
    ? "N/A"
    : Number(value).toFixed(decimals);

// A drawdown stored as a positive fraction, shown as "-22.7%".
export const drawdownOrNA = (value) =>
  value == null || !Number.isFinite(Number(value))
    ? "N/A"
    : `-${(Math.abs(Number(value)) * 100).toFixed(1)}%`;

export const formatNumber = (value, decimals = 0) => {
  const n = Number(value);
  if (!Number.isFinite(n)) return "N/A";
  return n.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
};

// "5 min ago" style label for an ISO timestamp.
export const timeAgo = (iso) => {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "-";
  const mins = Math.max(0, Math.round((Date.now() - then) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
};

export const initialsOf = (nameOrEmail) => {
  const text = String(nameOrEmail || "").trim();
  if (!text) return "U";
  const base = text.includes("@") ? text.split("@")[0] : text;
  const letters = base
    .split(/[\s._-]+/)
    .filter(Boolean)
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  return letters || "U";
};
