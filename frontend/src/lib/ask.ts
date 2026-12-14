import { API_URL } from "@/lib/api";
import { dateLocale, type Lang } from "@/lib/i18n";

// Types and the POST call for Feature 3 "Ask" (backend: POST /api/ask).

export const ASK_MODES = ["graph", "time", "vanilla"] as const;
export type AskMode = (typeof ASK_MODES)[number];

export type AskSource = {
  n: number;
  cited: boolean;
  id: number;
  title: string;
  title_th: string | null;
  url: string;
  source: string;
  published_at: string;
  coins: string[];
  score: number;
  also: { source: string; url: string }[];
};

export type AskFact = { date: string; text: string; article_id: number; n: number | null };

export type AskWindow = {
  start: string | null;
  end: string | null;
  // history: a follow-up without time words keeps the previous turn's window
  source: "question" | "llm" | "explicit" | "default" | "none" | "history";
  phrase: string | null;
};

export type AskResponse = {
  question: string;
  // the follow-up rewritten as a full question (null when it was asked as is)
  standalone_question?: string | null;
  mode: AskMode;
  lang: Lang;
  answer: string;
  window: AskWindow;
  sources: AskSource[];
  facts: AskFact[];
  entities: string[];
  related: { name: string; count: number }[];
  window_articles: number;
  timings: Record<string, number>;
};

// One earlier turn sent back so follow-ups work ("and the day after?"). Oldest first.
export type AskHistoryTurn = {
  question: string;
  answer: string;
  window: { start: string | null; end: string | null } | null;
};

export const ASK_HISTORY_TURNS = 3;

export type AskRequest = {
  question: string;
  lang: Lang;
  mode: AskMode;
  time_from?: string;
  time_to?: string;
  history?: AskHistoryTurn[];
};

export class AskOffline extends Error {}

export async function postAsk(body: AskRequest, signal?: AbortSignal): Promise<AskResponse> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new AskOffline("backend unreachable");
  }
  if (res.status === 503) throw new AskOffline(await res.text());
  if (!res.ok) throw new Error(`ask failed: ${res.status}`);
  return res.json() as Promise<AskResponse>;
}

const BKK = "Asia/Bangkok";
const DAY = 86_400_000;

function bkkMidnight(iso: string): boolean {
  const hm = new Intl.DateTimeFormat("en-GB", { timeZone: BKK, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(iso));
  return hm === "00:00";
}

// "11 Dec 2026", "9 – 11 Dec 2026" or, for rolling windows, dates with times.
export function formatWindow(w: AskWindow, lang: Lang): string | null {
  if (!w.start || !w.end) return null;
  const locale = dateLocale(lang);
  const start = new Date(w.start);
  const wholeDays = bkkMidnight(w.start) && bkkMidnight(w.end);
  if (wholeDays) {
    const fmt = new Intl.DateTimeFormat(locale, { timeZone: BKK, day: "numeric", month: "short", year: "numeric" });
    const last = new Date(Date.parse(w.end) - DAY);
    return last.getTime() <= start.getTime() ? fmt.format(start) : fmt.formatRange(start, last);
  }
  const fmt = new Intl.DateTimeFormat(locale, { timeZone: BKK, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  return fmt.formatRange(start, new Date(w.end));
}

export function formatDay(iso: string, lang: Lang): string {
  return new Intl.DateTimeFormat(dateLocale(lang), {
    timeZone: BKK,
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}
