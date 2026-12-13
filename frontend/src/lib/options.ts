import { apiGet } from "@/lib/api";

// Shapes returned by the backend's /api/options/* endpoints.
// Open interest (OI) and volume are in contracts; 1 contract = 1 BTC.

export type OptionsSummary = {
  snapshot_at: string;
  spot: number;
  call_oi: number;
  put_oi: number;
  put_call_ratio: number | null;
  oi_usd: number;
  call_volume: number;
  put_volume: number;
  volume_put_call_ratio: number | null;
  baseline_at: string | null;
  call_oi_change: number | null;
  put_oi_change: number | null;
  snapshots: number;
  first_snapshot_at: string;
  contracts: number;
};

export type ExpirySummary = {
  expiry: string; // YYYY-MM-DD
  days_to_expiry: number;
  underlying_price: number;
  call_oi: number;
  put_oi: number;
  put_call_ratio: number | null;
  oi_usd: number;
  call_volume: number;
  put_volume: number;
  max_pain: number | null;
  atm_iv: number | null;
};

export type StrikeRow = {
  strike: number;
  call_oi: number;
  put_oi: number;
  call_volume: number;
  put_volume: number;
  call_oi_change: number | null;
  put_oi_change: number | null;
  call_iv: number | null;
  put_iv: number | null;
  iv: number | null;
  payout_usd: number;
};

export type ExpiryDetail = ExpirySummary & {
  snapshot_at: string;
  baseline_at: string | null;
  strikes: StrikeRow[];
};

export type HistoryPoint = {
  snapshot_at: string;
  price: number;
  call_oi: number;
  put_oi: number;
  put_call_ratio: number | null;
  max_pain?: number | null;
  atm_iv?: number | null;
};

export const RANGES = ["near", "all"] as const;
export type Range = (typeof RANGES)[number];
// "near" shows strikes within this share of the price, where most OI sits.
export const NEAR_BAND = 0.3;

export type OptionsParams = { expiry?: string; range: Range };

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

export function parseOptionsParams(
  sp: Record<string, string | string[] | undefined>,
): OptionsParams {
  const expiry = first(sp.expiry);
  const range = first(sp.range);
  return {
    expiry: expiry && /^\d{4}-\d{2}-\d{2}$/.test(expiry) ? expiry : undefined,
    range: range === "all" ? "all" : "near",
  };
}

export function optionsHref(current: OptionsParams, change: Partial<OptionsParams>): string {
  const next = { ...current, ...change };
  const params = new URLSearchParams();
  if (next.expiry) params.set("expiry", next.expiry);
  if (next.range !== "near") params.set("range", next.range);
  const qs = params.toString();
  return qs ? `/options?${qs}` : "/options";
}

// Default expiry: the biggest one (by OI in USD) settling within ~5 weeks,
// the one traders usually watch. Falls back to the nearest.
export function defaultExpiry(expiries: ExpirySummary[]): string | undefined {
  const soon = expiries.filter((e) => e.days_to_expiry <= 35 && e.oi_usd > 0);
  const pool = soon.length ? soon : expiries;
  return pool.reduce<ExpirySummary | undefined>(
    (best, e) => (!best || e.oi_usd > best.oi_usd ? e : best),
    undefined,
  )?.expiry;
}

export const fetchOptionsSummary = () => apiGet<OptionsSummary>("/api/options/summary");
export const fetchExpiries = () => apiGet<ExpirySummary[]>("/api/options/expiries");
export const fetchExpiry = (expiry: string) =>
  apiGet<ExpiryDetail>(`/api/options/strikes?expiry=${expiry}`);
export const fetchHistory = (expiry?: string) =>
  apiGet<HistoryPoint[]>(`/api/options/history?days=14${expiry ? `&expiry=${expiry}` : ""}`);

// ---- number formatting (numbers stay in English digits in both languages)

const usdCompact = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 1,
});
const usd = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});
const num = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export const fmtUsd = (n: number) => usd.format(n);
export const fmtUsdCompact = (n: number) => usdCompact.format(n);
export const fmtBtc = (n: number) => `${num.format(n)} BTC`;
export const fmtStrike = (n: number) => (n >= 1000 ? `${n / 1000}k` : String(n));
export const fmtPct = (n: number, digits = 1) =>
  `${n > 0 ? "+" : ""}${n.toFixed(digits)}%`;
export const fmtSigned = (n: number) => `${n > 0 ? "+" : ""}${num.format(n)}`;

export function fmtExpiry(expiry: string, lang: "en" | "th"): string {
  // Gregorian years in Thai too: expiry codes on exchanges use them.
  return new Intl.DateTimeFormat(lang === "th" ? "th-TH-u-ca-gregory" : "en-GB", {
    day: "numeric",
    month: "short",
    year: "2-digit",
    timeZone: "UTC",
  }).format(new Date(`${expiry}T08:00:00Z`));
}

export function fmtTime(iso: string, lang: "en" | "th"): string {
  return new Intl.DateTimeFormat(lang === "th" ? "th-TH" : "en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Bangkok",
  }).format(new Date(iso));
}
