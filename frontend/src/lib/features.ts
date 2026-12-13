export type Feature = {
  name: string;
  href: string;
  summary: string;
  weeks: string;
  accent: string;
};

export const features: Feature[] = [
  {
    name: "News",
    href: "/news",
    summary:
      "Crypto news from many sources, summarized, tagged and de-duplicated.",
    weeks: "Weeks 2-3",
    accent: "from-blue-600 to-blue-400",
  },
  {
    name: "Options",
    href: "/options",
    summary:
      "BTC options on Deribit: open interest by strike, put/call ratio, max pain and implied volatility.",
    weeks: "Weeks 3-4",
    accent: "from-orange-600 to-amber-400",
  },
  {
    name: "Ask",
    href: "/ask",
    summary:
      "Ask about the news in any time window. Answers cite their sources.",
    weeks: "Weeks 5-8",
    accent: "from-purple-600 to-fuchsia-400",
  },
  {
    name: "Brief",
    href: "/brief",
    summary:
      "A one-minute market brief every morning at 07:00 (UTC+7), written by a LangGraph agent with every number checked against our data.",
    weeks: "Week 9",
    accent: "from-green-600 to-emerald-400",
  },
];
