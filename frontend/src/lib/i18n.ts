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
  opt: {
    snapshot: (ago: string, time: string) => `Deribit snapshot ${ago} · ${time} (UTC+7)`,
    price: "BTC price",
    openInterest: "Open interest",
    oiSplit: (calls: string, puts: string) => `Calls ${calls} · Puts ${puts}`,
    pcr: "Put/Call ratio",
    pcrHint: "Put OI ÷ call OI. Above 1: more bets on a fall or more protection.",
    volumeRatio: (x: string) => `24h volume ratio ${x}`,
    oiChange: "OI change",
    vsBaseline: (ago: string) => `vs ${ago}`,
    noBaseline: "Needs a second snapshot.",
    expiries: "Expiry",
    daysLeft: (d: number) => (d < 1 ? `${Math.round(d * 24)}h left` : `${Math.round(d)}d left`),
    maxPain: "Max pain",
    maxPainHint: "The settlement price at which option buyers are paid the least.",
    fromPrice: (pct: string) => `${pct} from price`,
    atmIv: "ATM IV",
    atmIvHint: "Implied volatility at the current price: the yearly move the market prices in.",
    oiByStrike: "Open interest by strike",
    oiByStrikeHint: "Calls above the line, puts below. Tall bars are prices many traders bet on.",
    calls: "Calls",
    puts: "Puts",
    priceLine: "Price",
    near: "Near price",
    all: "All strikes",
    smile: "Volatility smile",
    smileHint: "IV by strike. Higher on one side means that side's options cost more.",
    term: "Term structure",
    termHint: "ATM IV for each expiry. Shows if traders expect more movement soon or later.",
    history: "Put/Call ratio over time",
    historyHint: "All expiries, one point per hourly snapshot. Hover a point for the OI.",
    maxPainHistory: "Max pain vs price",
    maxPainHistoryHint: "For the selected expiry. Max pain often pulls toward price near expiry.",
    collecting: (n: number, since: string) =>
      `Collecting history: ${n} hourly ${n === 1 ? "snapshot" : "snapshots"} since ${since}. These charts fill in over the next days.`,
    noSnapshot: "No options snapshot yet. The collector saves one every hour.",
    noOi: "No open interest in this expiry yet.",
    strike: "Strike",
    glossaryTitle: "What do these words mean?",
    glossary: [
      ["Option", "A contract that gives the right to buy (call) or sell (put) BTC at a set price (the strike) on a set date (the expiry)."],
      ["Open interest (OI)", "How many contracts are still open. One Deribit BTC option is 1 BTC."],
      ["Put/Call ratio", "Put OI divided by call OI. Above 1 means more puts than calls."],
      ["Max pain", "The settlement price at which option buyers would get the least money in total."],
      ["Implied volatility (IV)", "How much movement the option prices expect, as a yearly %. Higher IV means pricier options."],
    ] as [string, string][],
    disclaimer:
      "Max pain, put/call ratio and IV describe how traders are positioned. They are not buy or sell signals.",
  },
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
  opt: {
    snapshot: (ago: string, time: string) => `ข้อมูลจาก Deribit ${ago} · ${time} (เวลาไทย)`,
    price: "ราคา BTC",
    openInterest: "สัญญาที่เปิดค้าง (OI)",
    oiSplit: (calls: string, puts: string) => `Call ${calls} · Put ${puts}`,
    pcr: "อัตราส่วน Put/Call",
    pcrHint: "OI ฝั่ง Put ÷ ฝั่ง Call ถ้าเกิน 1 แปลว่ามีคนป้องกันขาลงหรือเดิมพันว่าราคาลงมากกว่า",
    volumeRatio: (x: string) => `อัตราส่วนวอลุ่ม 24 ชม. ${x}`,
    oiChange: "OI เปลี่ยนไป",
    vsBaseline: (ago: string) => `เทียบกับ ${ago}`,
    noBaseline: "ต้องมีข้อมูลอย่างน้อย 2 รอบ",
    expiries: "วันหมดอายุ",
    daysLeft: (d: number) => (d < 1 ? `อีก ${Math.round(d * 24)} ชม.` : `อีก ${Math.round(d)} วัน`),
    maxPain: "Max pain",
    maxPainHint: "ราคาตอนหมดอายุที่ทำให้ฝั่งผู้ซื้อออปชันได้เงินรวมน้อยที่สุด",
    fromPrice: (pct: string) => `ห่างจากราคาปัจจุบัน ${pct}`,
    atmIv: "IV ที่ราคาปัจจุบัน",
    atmIvHint: "ความผันผวนที่ตลาดคาดไว้ต่อปี ยิ่งสูง ตลาดยิ่งคาดว่าราคาจะเหวี่ยงแรง",
    oiByStrike: "OI แยกตามราคาใช้สิทธิ์ (strike)",
    oiByStrikeHint: "Call อยู่เหนือเส้น Put อยู่ใต้เส้น แท่งสูงคือระดับราคาที่มีคนเดิมพันไว้เยอะ",
    calls: "Call",
    puts: "Put",
    priceLine: "ราคา",
    near: "ใกล้ราคา",
    all: "ทุก strike",
    smile: "Volatility smile",
    smileHint: "IV แยกตาม strike ฝั่งไหนสูงกว่า แปลว่าออปชันฝั่งนั้นแพงกว่า",
    term: "IV ตามวันหมดอายุ",
    termHint: "IV ที่ราคาปัจจุบันของแต่ละวันหมดอายุ ดูว่าตลาดคาดว่าจะผันผวนช่วงใกล้หรือไกล",
    history: "อัตราส่วน Put/Call ตามเวลา",
    historyHint: "รวมทุกวันหมดอายุ 1 จุดต่อการเก็บข้อมูล 1 ครั้ง (ทุกชั่วโมง) ชี้ที่จุดเพื่อดู OI",
    maxPainHistory: "Max pain เทียบกับราคา",
    maxPainHistoryHint: "ของวันหมดอายุที่เลือก ใกล้วันหมดอายุราคามักขยับเข้าหา max pain",
    collecting: (n: number, since: string) =>
      `กำลังสะสมข้อมูลย้อนหลัง: เก็บแล้ว ${n} รอบ (ทุกชั่วโมง) ตั้งแต่ ${since} กราฟจะเต็มขึ้นในอีกไม่กี่วัน`,
    noSnapshot: "ยังไม่มีข้อมูลออปชัน ตัวเก็บข้อมูลจะบันทึกทุกชั่วโมง",
    noOi: "วันหมดอายุนี้ยังไม่มีสัญญาที่เปิดค้าง",
    strike: "Strike",
    glossaryTitle: "ศัพท์เหล่านี้หมายถึงอะไร",
    glossary: [
      ["ออปชัน (Option)", "สัญญาที่ให้สิทธิ์ซื้อ (Call) หรือขาย (Put) BTC ที่ราคาที่ตกลงไว้ (strike) ในวันที่กำหนด (วันหมดอายุ)"],
      ["Open interest (OI)", "จำนวนสัญญาที่ยังเปิดค้างอยู่ ออปชัน BTC บน Deribit 1 สัญญา = 1 BTC"],
      ["อัตราส่วน Put/Call", "OI ฝั่ง Put หารด้วยฝั่ง Call ถ้าเกิน 1 แปลว่ามี Put มากกว่า Call"],
      ["Max pain", "ราคาตอนหมดอายุที่ทำให้ผู้ซื้อออปชันทั้งหมดได้เงินรวมน้อยที่สุด"],
      ["Implied volatility (IV)", "ความผันผวนที่ราคาออปชันสะท้อนออกมา คิดเป็น % ต่อปี IV สูง = ออปชันแพง"],
    ],
    disclaimer:
      "Max pain, อัตราส่วน Put/Call และ IV บอกแค่ว่าเทรดเดอร์วางสถานะไว้อย่างไร ไม่ใช่สัญญาณซื้อหรือขาย",
  },
};

export const dict: Record<Lang, typeof en> = { en, th };
