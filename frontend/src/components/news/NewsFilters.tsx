import Link from "next/link";
import { dict, type Lang } from "@/lib/i18n";
import {
  HOUR_OPTIONS,
  SENTIMENTS,
  newsHref,
  type CoinCount,
  type NewsFilters as Filters,
} from "@/lib/news";

function Chip({
  href,
  active,
  children,
}: {
  href: string;
  active: boolean;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      scroll={false}
      aria-current={active ? "true" : undefined}
      className={`rounded-full border px-3 py-1 text-xs transition-colors ${
        active
          ? "border-blue-400/60 bg-blue-500/15 text-white"
          : "border-white/10 text-zinc-400 hover:border-white/30 hover:text-white"
      }`}
    >
      {children}
    </Link>
  );
}

export default function NewsFilters({
  filters,
  coins,
  lang,
}: {
  filters: Filters;
  coins: CoinCount[];
  lang: Lang;
}) {
  const t = dict[lang];
  // Keep the selected coin visible even when it is not in the top list.
  const coinList =
    filters.coin && !coins.some((c) => c.coin === filters.coin)
      ? [{ coin: filters.coin, count: 0 }, ...coins]
      : coins;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {HOUR_OPTIONS.map((h) => (
          <Chip key={h} href={newsHref(filters, { hours: h })} active={filters.hours === h}>
            {t.hours[h]}
          </Chip>
        ))}
        <span className="mx-1 w-px bg-white/10" aria-hidden />
        <Chip href={newsHref(filters, { sentiment: undefined })} active={!filters.sentiment}>
          {t.allMoods}
        </Chip>
        {SENTIMENTS.map((s) => (
          <Chip
            key={s}
            href={newsHref(filters, { sentiment: s })}
            active={filters.sentiment === s}
          >
            {t.sentiment[s]}
          </Chip>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <Chip href={newsHref(filters, { coin: undefined })} active={!filters.coin}>
          {t.allCoins}
        </Chip>
        {coinList.map((c) => (
          <Chip
            key={c.coin}
            href={newsHref(filters, { coin: c.coin })}
            active={filters.coin === c.coin}
          >
            {c.coin}
            {c.count > 0 && <span className="ml-1 text-zinc-500">{c.count}</span>}
          </Chip>
        ))}
      </div>
    </div>
  );
}
