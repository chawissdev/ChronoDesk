// Small two-language dictionary. Server code reads the chosen language from
// the "lang" cookie (see lib/lang.ts); English is the default.

export const LANGS = ["en", "th"] as const;
export type Lang = (typeof LANGS)[number];

export function isLang(value: unknown): value is Lang {
  return typeof value === "string" && (LANGS as readonly string[]).includes(value);
}

const en = {
  hours: { 24: "24 hours", 72: "3 days", 168: "7 days" } as Record<number, string>,
  allCoins: "All coins",
  allMoods: "Any mood",
  sentiment: { bullish: "Bullish", bearish: "Bearish", neutral: "Neutral" } as Record<string, string>,
  event: {
    regulation: "Regulation",
    etf: "ETF",
    hack: "Hack",
    macro: "Macro",
    market: "Market",
    adoption: "Adoption",
    defi: "DeFi",
    listing: "Listing",
    other: "Other",
  } as Record<string, string>,
  pending: "AI summary is on its way.",
  noNews: "No news matches these filters. Try a longer time range.",
  offlineTitle: "Can't reach the ChronoDesk backend.",
  offlineHint: "Start it with: cd backend && uv run chronodesk-backend",
  stories: (n: number) => `${n} ${n === 1 ? "story" : "stories"}`,
  alsoOn: "Also on",
  nSources: (n: number) => `${n} sources`,
  aiNote: "Summaries are AI-written and can be wrong. Read the source before you act.",
  ago: (mins: number) =>
    mins < 1
      ? "just now"
      : mins < 60
        ? `${mins}m ago`
        : mins < 1440
          ? `${Math.floor(mins / 60)}h ago`
          : `${Math.floor(mins / 1440)}d ago`,
};

const th: typeof en = {
  hours: { 24: "24 ชม.", 72: "3 วัน", 168: "7 วัน" },
  allCoins: "ทุกเหรียญ",
  allMoods: "ทุกมุมมอง",
  sentiment: { bullish: "เชิงบวก", bearish: "เชิงลบ", neutral: "เป็นกลาง" },
  event: {
    regulation: "กฎหมาย/กำกับ",
    etf: "ETF",
    hack: "แฮ็ก",
    macro: "เศรษฐกิจมหภาค",
    market: "ตลาด",
    adoption: "การนำไปใช้",
    defi: "DeFi",
    listing: "ลิสต์เหรียญ",
    other: "อื่น ๆ",
  },
  pending: "AI กำลังสรุปข่าวนี้",
  noNews: "ไม่มีข่าวตามตัวกรองนี้ ลองเลือกช่วงเวลาที่ยาวขึ้น",
  offlineTitle: "เชื่อมต่อ backend ของ ChronoDesk ไม่ได้",
  offlineHint: "เปิดด้วยคำสั่ง: cd backend && uv run chronodesk-backend",
  stories: (n: number) => `${n} ข่าว`,
  alsoOn: "ลงข่าวด้วย",
  nSources: (n: number) => `${n} แหล่งข่าว`,
  aiNote: "สรุปและคำแปลเขียนโดย AI อาจผิดพลาดได้ ควรอ่านต้นฉบับก่อนตัดสินใจ",
  ago: (mins: number) =>
    mins < 1
      ? "เมื่อสักครู่"
      : mins < 60
        ? `${mins} นาทีที่แล้ว`
        : mins < 1440
          ? `${Math.floor(mins / 60)} ชม.ที่แล้ว`
          : `${Math.floor(mins / 1440)} วันที่แล้ว`,
};

export const dict: Record<Lang, typeof en> = { en, th };
