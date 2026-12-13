import { connection } from "next/server";
import { apiGet } from "@/lib/api";

export type Sentiment = "bullish" | "bearish" | "neutral";

export type StorySource = {
  source: string;
  url: string;
  published_at: string;
};

// One card on /news: a cluster of articles about the same event.
export type Story = {
  id: number;
  title: string;
  title_th: string | null;
  summary: string | null;
  summary_th: string | null;
  url: string;
  coins: string[];
  sentiment: Sentiment | null;
  event_type: string | null;
  published_at: string;
  updated_at: string;
  sources: StorySource[];
  source_count: number;
  article_count: number;
};

export type CoinCount = { coin: string; count: number };

export const HOUR_OPTIONS = [24, 72, 168] as const;
export const SENTIMENTS: Sentiment[] = ["bullish", "bearish", "neutral"];

export type NewsFilters = {
  hours: number;
  coin?: string;
  sentiment?: Sentiment;
};

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

// Turns raw URL search params into safe filter values.
export function parseFilters(
  sp: Record<string, string | string[] | undefined>,
): NewsFilters {
  const hours = Number(first(sp.hours));
  const coin = first(sp.coin)?.toUpperCase();
  const sentiment = first(sp.sentiment) as Sentiment | undefined;
  return {
    hours: (HOUR_OPTIONS as readonly number[]).includes(hours) ? hours : 24,
    coin: coin && /^[A-Z0-9]{2,10}$/.test(coin) ? coin : undefined,
    sentiment: sentiment && SENTIMENTS.includes(sentiment) ? sentiment : undefined,
  };
}

// Builds a /news link that keeps the current filters and applies changes.
export function newsHref(current: NewsFilters, change: Partial<NewsFilters>): string {
  const next = { ...current, ...change };
  const params = new URLSearchParams();
  if (next.hours !== 24) params.set("hours", String(next.hours));
  if (next.coin) params.set("coin", next.coin);
  if (next.sentiment) params.set("sentiment", next.sentiment);
  const qs = params.toString();
  return qs ? `/news?${qs}` : "/news";
}

// "Now" for the "5m ago" labels. Waiting for the request first tells Next.js
// this value belongs to the request, never to a prerendered shell.
export async function requestTime(): Promise<number> {
  await connection();
  return Date.now();
}

export function fetchStories(f: NewsFilters): Promise<Story[]> {
  const params = new URLSearchParams({ hours: String(f.hours), limit: "60" });
  if (f.coin) params.set("coin", f.coin);
  if (f.sentiment) params.set("sentiment", f.sentiment);
  return apiGet<Story[]>(`/api/news?${params}`);
}

export function fetchCoins(hours: number): Promise<CoinCount[]> {
  return apiGet<CoinCount[]>(`/api/news/coins?hours=${hours}&limit=12`);
}
