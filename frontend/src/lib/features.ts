import type { Lang } from "@/lib/i18n";

type FeatureText = {
  title: string; // big title in the page header
  summary: string;
  weeks: string;
};

export type Feature = {
  name: string; // short English name, used in the top bar and as the card title on "/"
  href: string;
  accent: string;
  text: Record<Lang, FeatureText>;
};

export const features: Feature[] = [
  {
    name: "News",
    href: "/news",
    accent: "from-blue-600 to-blue-400",
    text: {
      en: {
        title: "News",
        summary: "Crypto news from many sources, summarized, tagged and de-duplicated.",
        weeks: "Weeks 2-3",
      },
      th: {
        title: "ข่าวคริปโต",
        summary: "ข่าวคริปโตจากหลายสำนัก สรุปให้ ติดแท็ก และรวมข่าวเดียวกันจากหลายเว็บไว้ในการ์ดเดียว",
        weeks: "สัปดาห์ที่ 2-3",
      },
    },
  },
  {
    name: "Options",
    href: "/options",
    accent: "from-orange-600 to-amber-400",
    text: {
      en: {
        title: "BTC Options",
        summary:
          "BTC options on Deribit: open interest by strike, put/call ratio, max pain and implied volatility.",
        weeks: "Weeks 3-4",
      },
      th: {
        title: "ออปชัน BTC",
        summary:
          "ออปชัน BTC บน Deribit: สัญญาที่เปิดค้างแยกตาม strike อัตราส่วน Put/Call, max pain และความผันผวนแฝง (IV)",
        weeks: "สัปดาห์ที่ 3-4",
      },
    },
  },
  {
    name: "Ask",
    href: "/ask",
    accent: "from-purple-600 to-fuchsia-400",
    text: {
      en: {
        title: "Ask",
        summary: "Ask about the news in any time window. Answers cite their sources.",
        weeks: "Weeks 5-8",
      },
      th: {
        title: "ถามข่าว",
        summary: "ถามเรื่องข่าวในช่วงเวลาไหนก็ได้ ถามต่อเนื่องได้ และทุกคำตอบอ้างอิงแหล่งข่าว",
        weeks: "สัปดาห์ที่ 5-8",
      },
    },
  },
  {
    name: "Brief",
    href: "/brief",
    accent: "from-green-600 to-emerald-400",
    text: {
      en: {
        title: "Morning Brief",
        summary:
          "A one-minute market brief every morning at 07:00 (UTC+7), written by a LangGraph agent with every number checked against our data.",
        weeks: "Week 9",
      },
      th: {
        title: "สรุปตลาดยามเช้า",
        summary:
          "สรุปตลาดอ่านจบใน 1 นาที ทุกเช้า 07:00 น. (เวลาไทย) เขียนโดยเอเจนต์ LangGraph และตรวจตัวเลขทุกตัวกับข้อมูลของเรา",
        weeks: "สัปดาห์ที่ 9",
      },
    },
  },
];

export const featureAt = (href: string) => features.find((f) => f.href === href)!;
