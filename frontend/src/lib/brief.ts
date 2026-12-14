import { apiGet } from "@/lib/api";
import { dateLocale, type Lang } from "@/lib/i18n";
import type { Sentiment, StorySource } from "@/lib/news";

export type BriefStatus = "ok" | "no_ai" | "no_news";

export type BriefStory = {
  n: number;
  id: number;
  title: string;
  title_th: string | null;
  summary: string | null;
  summary_th: string | null;
  url: string;
  sources: StorySource[];
  coins: string[];
  event_type: string | null;
  sentiment: Sentiment | null;
  published_at: string;
  score: number;
};

export type BriefExpiry = {
  expiry: string;
  days_to_expiry: number;
  max_pain: number | null;
  atm_iv: number | null;
  put_call_ratio: number | null;
  oi_usd: number;
  underlying_price: number | null;
};

// Numbers straight from the options snapshot table (never from model text).
export type BriefOptions = {
  snapshot_at: string;
  baseline_at: string | null;
  snapshots_in_window: number;
  spot: number;
  baseline_spot: number | null;
  spot_change_pct: number | null;
  put_call_ratio: number | null;
  baseline_put_call_ratio: number | null;
  volume_put_call_ratio: number | null;
  call_oi: number;
  put_oi: number;
  call_oi_change: number | null;
  put_oi_change: number | null;
  oi_usd: number;
  nearest: BriefExpiry | null;
  biggest: BriefExpiry | null;
};

export type Brief = {
  date: string;
  status: BriefStatus;
  complete: boolean;
  window: { start: string; end: string };
  headline: Record<Lang, string>;
  overview: { en: string; th: string; cites: number[] }[];
  stories: BriefStory[];
  options: BriefOptions | null;
  facts: { date: string; text: string; text_th?: string | null; n: number }[];
  stats: { articles: number; stories: number; waiting_for_ai?: number };
  checks: {
    numbers_checked: number;
    numbers_verified: number;
    dropped: { text: string; reason: string }[];
    thai_fallbacks: number;
    headline_replaced: boolean;
  };
  models: { writer: string; translator: string } | null;
  disclaimer: Record<Lang, string>;
  timings: Record<string, number>;
  generated_at: string;
  attempts: number;
  duration_s: number | null;
};

export type BriefListItem = {
  date: string;
  status: BriefStatus;
  complete: boolean;
  generated_at: string;
  headline: Record<Lang, string>;
  stories: number;
};

const DAY = /^\d{4}-\d{2}-\d{2}$/;

export function parseDay(value: string | string[] | undefined): string | undefined {
  const v = Array.isArray(value) ? value[0] : value;
  return v && DAY.test(v) && !Number.isNaN(Date.parse(v)) ? v : undefined;
}

export const fetchLatestBrief = () => apiGet<Brief>("/api/brief/latest");
export const fetchBrief = (day: string) => apiGet<Brief>(`/api/brief/${day}`);
export const fetchBriefs = (limit = 30) => apiGet<BriefListItem[]>(`/api/briefs?limit=${limit}`);

// "Sun 13 Dec 2026" (Thai: Thai names, Gregorian year, like the rest of the site).
export function fmtDay(day: string, lang: Lang, long = true): string {
  return new Intl.DateTimeFormat(dateLocale(lang), {
    weekday: long ? "short" : undefined,
    day: "numeric",
    month: "short",
    year: long ? "numeric" : undefined,
    timeZone: "UTC",
  }).format(new Date(`${day}T00:00:00Z`));
}

// Splits "BTC fell [1][2]." into text and citation numbers, keeping their place.
export function citeParts(text: string): (string | number)[] {
  return text.split(/(\[\d+\])/).flatMap((part): (string | number)[] => {
    const m = part.match(/^\[(\d+)\]$/);
    return m ? [Number(m[1])] : part ? [part] : [];
  });
}
