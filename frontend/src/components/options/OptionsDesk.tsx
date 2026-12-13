import Link from "next/link";
import type { ReactNode } from "react";
import { COLORS, Legend, LineChart, OiByStrikeChart } from "@/components/options/charts";
import { dict, type Lang } from "@/lib/i18n";
import { getLang } from "@/lib/lang";
import { requestTime } from "@/lib/news";
import {
  NEAR_BAND,
  RANGES,
  defaultExpiry,
  fetchExpiries,
  fetchExpiry,
  fetchHistory,
  fetchOptionsSummary,
  fmtBtc,
  fmtExpiry,
  fmtPct,
  fmtSigned,
  fmtStrike,
  fmtTime,
  fmtUsd,
  fmtUsdCompact,
  optionsHref,
  parseOptionsParams,
  type ExpiryDetail,
  type ExpirySummary,
  type HistoryPoint,
  type OptionsParams,
} from "@/lib/options";

type T = (typeof dict)[Lang];

// The per-request part of /options: reads the chosen expiry and language,
// loads the latest Deribit snapshot from the backend and draws everything.
// Render it inside <Suspense>.
export default async function OptionsDesk({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [sp, lang] = await Promise.all([searchParams, getLang()]);
  const t = dict[lang];
  const params = parseOptionsParams(sp);

  const [summary, expiries] = await Promise.all([
    fetchOptionsSummary().catch((e: Error) => (e.message.endsWith("404") ? "missing" : "offline")),
    fetchExpiries().catch(() => [] as ExpirySummary[]),
  ]);
  if (summary === "offline") return <Offline t={t} />;
  if (summary === "missing" || expiries.length === 0) return <Notice>{t.opt.noSnapshot}</Notice>;

  const expiry =
    params.expiry && expiries.some((e) => e.expiry === params.expiry)
      ? params.expiry
      : defaultExpiry(expiries)!;
  const current = { ...params, expiry };
  const [detail, history, expiryHistory] = await Promise.all([
    fetchExpiry(expiry).catch(() => null),
    fetchHistory().catch(() => [] as HistoryPoint[]),
    fetchHistory(expiry).catch(() => [] as HistoryPoint[]),
  ]);

  const now = await requestTime();
  const minsAgo = (iso: string) => Math.round((now - Date.parse(iso)) / 60000);
  const o = t.opt;
  const oiChange =
    summary.call_oi_change !== null && summary.put_oi_change !== null
      ? summary.call_oi_change + summary.put_oi_change
      : null;

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label={o.price}
          value={fmtUsd(summary.spot)}
          sub={o.snapshot(t.ago(minsAgo(summary.snapshot_at)), fmtTime(summary.snapshot_at, lang))}
        />
        <Stat
          label={o.openInterest}
          value={fmtUsdCompact(summary.oi_usd)}
          sub={o.oiSplit(fmtBtc(summary.call_oi), fmtBtc(summary.put_oi))}
        />
        <Stat
          label={o.pcr}
          hint={o.pcrHint}
          value={summary.put_call_ratio?.toFixed(2) ?? "–"}
          sub={o.volumeRatio(summary.volume_put_call_ratio?.toFixed(2) ?? "–")}
        />
        <Stat
          label={o.oiChange}
          value={oiChange === null ? "–" : `${fmtSigned(oiChange)} BTC`}
          tone={oiChange === null || oiChange === 0 ? undefined : oiChange > 0 ? "up" : "down"}
          sub={
            summary.baseline_at
              ? `${o.vsBaseline(t.ago(minsAgo(summary.baseline_at)))} · ${o.calls} ${fmtSigned(summary.call_oi_change!)} · ${o.puts} ${fmtSigned(summary.put_oi_change!)}`
              : o.noBaseline
          }
        />
      </div>

      <ExpiryPicker expiries={expiries} current={current} lang={lang} t={t} />

      {detail ? (
        <ExpiryPanel detail={detail} current={current} lang={lang} t={t} />
      ) : (
        <Offline t={t} />
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {detail && <SmilePanel detail={detail} range={current.range} lang={lang} t={t} />}
        <TermPanel expiries={expiries} selected={expiry} lang={lang} t={t} />
      </div>

      {summary.snapshots < 24 && (
        <Notice>{o.collecting(summary.snapshots, fmtTime(summary.first_snapshot_at, lang))}</Notice>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title={o.history} hint={o.historyHint}>
          {history.length > 0 && (
            <LineChart
              series={[
                {
                  label: o.pcr,
                  color: COLORS.maxPain,
                  points: history.map((p) => ({
                    x: Date.parse(p.snapshot_at),
                    y: p.put_call_ratio,
                    title: `${fmtTime(p.snapshot_at, lang)}\n${o.pcr}: ${p.put_call_ratio}\n${o.calls}: ${fmtBtc(p.call_oi)}\n${o.puts}: ${fmtBtc(p.put_oi)}`,
                  })),
                },
              ]}
              xFmt={(x) => fmtTime(new Date(x).toISOString(), lang)}
              yFmt={(y) => y.toFixed(3)}
              yPad={0.5}
            />
          )}
        </Panel>
        <Panel title={`${o.maxPainHistory} · ${fmtExpiry(expiry, lang)}`} hint={o.maxPainHistoryHint}>
          <Legend
            items={[
              { label: o.priceLine, color: COLORS.price },
              { label: o.maxPain, color: COLORS.maxPain, dashed: true },
            ]}
          />
          {expiryHistory.length > 0 && (
            <LineChart
              series={[
                {
                  label: o.priceLine,
                  color: COLORS.price,
                  points: expiryHistory.map((p) => ({
                    x: Date.parse(p.snapshot_at),
                    y: p.price,
                    title: `${fmtTime(p.snapshot_at, lang)}\n${o.priceLine}: ${fmtUsd(p.price)}`,
                  })),
                },
                {
                  label: o.maxPain,
                  color: COLORS.maxPain,
                  dashed: true,
                  points: expiryHistory.map((p) => ({
                    x: Date.parse(p.snapshot_at),
                    y: p.max_pain ?? null,
                    title: `${fmtTime(p.snapshot_at, lang)}\n${o.maxPain}: ${p.max_pain ? fmtUsd(p.max_pain) : "–"}`,
                  })),
                },
              ]}
              xFmt={(x) => fmtTime(new Date(x).toISOString(), lang)}
              yFmt={(y) => fmtStrike(Math.round(y))}
            />
          )}
        </Panel>
      </div>

      <Glossary t={t} />
      <p className="text-xs text-zinc-500">{o.disclaimer}</p>
    </div>
  );
}

function Stat({
  label,
  value,
  sub,
  hint,
  tone,
}: {
  label: string;
  value: string;
  sub?: string;
  hint?: string;
  tone?: "up" | "down";
}) {
  const color = tone === "up" ? "text-emerald-300" : tone === "down" ? "text-rose-300" : "text-white";
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
      <p className="text-xs text-zinc-400" title={hint}>
        {label}
        {hint && <span className="ml-1 cursor-help text-zinc-600">ⓘ</span>}
      </p>
      <p className={`mt-1 text-2xl font-semibold tabular-nums ${color}`}>{value}</p>
      {sub && <p className="mt-1 text-xs text-zinc-500">{sub}</p>}
    </div>
  );
}

function Panel({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="space-y-3 rounded-xl border border-white/10 bg-white/[0.02] p-4">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        {hint && <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>}
      </div>
      {children}
    </section>
  );
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-xl border border-dashed border-white/15 p-4 text-sm text-zinc-400">{children}</p>
  );
}

function Offline({ t }: { t: T }) {
  return (
    <div className="rounded-xl border border-rose-400/30 bg-rose-500/5 p-6 text-sm">
      <p className="font-medium text-rose-200">{t.offlineTitle}</p>
      <p className="mt-1 font-mono text-xs text-zinc-400">{t.offlineHint}</p>
    </div>
  );
}

function ExpiryPicker({
  expiries,
  current,
  lang,
  t,
}: {
  expiries: ExpirySummary[];
  current: OptionsParams;
  lang: Lang;
  t: T;
}) {
  return (
    <nav aria-label={t.opt.expiries} className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
      {expiries.map((e) => {
        const active = e.expiry === current.expiry;
        return (
          <Link
            key={e.expiry}
            href={optionsHref(current, { expiry: e.expiry })}
            aria-current={active ? "page" : undefined}
            scroll={false}
            className={`shrink-0 rounded-lg border px-3 py-2 text-xs transition-colors ${
              active
                ? "border-amber-400/60 bg-amber-400/10 text-white"
                : "border-white/10 text-zinc-400 hover:border-white/25 hover:text-white"
            } ${e.oi_usd === 0 && !active ? "opacity-50" : ""}`}
          >
            <span className="block font-medium">{fmtExpiry(e.expiry, lang)}</span>
            <span className="block text-[11px] text-zinc-500">
              {t.opt.daysLeft(e.days_to_expiry)} · {fmtUsdCompact(e.oi_usd)}
            </span>
          </Link>
        );
      })}
    </nav>
  );
}

// "near": strikes within ±30% of the price, stretched to include max pain.
function inRange(strike: number, spot: number, range: OptionsParams["range"], maxPain?: number | null) {
  if (range === "all") return true;
  const lo = Math.min(spot * (1 - NEAR_BAND), maxPain ?? Infinity);
  const hi = Math.max(spot * (1 + NEAR_BAND), maxPain ?? -Infinity);
  return strike >= lo && strike <= hi;
}

function ExpiryPanel({
  detail,
  current,
  lang,
  t,
}: {
  detail: ExpiryDetail;
  current: OptionsParams;
  lang: Lang;
  t: T;
}) {
  const o = t.opt;
  const spot = detail.underlying_price;
  const strikes = detail.strikes.filter((s) => inRange(s.strike, spot, current.range, detail.max_pain));
  const hasOi = detail.call_oi + detail.put_oi > 0;

  return (
    <Panel title={`${fmtExpiry(detail.expiry, lang)} · ${o.daysLeft(detail.days_to_expiry)}`}>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Mini
          label={o.maxPain}
          hint={o.maxPainHint}
          value={detail.max_pain ? fmtUsd(detail.max_pain) : "–"}
          sub={detail.max_pain ? o.fromPrice(fmtPct((detail.max_pain / spot - 1) * 100)) : undefined}
          color={COLORS.maxPain}
        />
        <Mini label={o.pcr} hint={o.pcrHint} value={detail.put_call_ratio?.toFixed(2) ?? "–"} />
        <Mini label={o.atmIv} hint={o.atmIvHint} value={detail.atm_iv ? `${detail.atm_iv.toFixed(1)}%` : "–"} />
        <Mini
          label={o.openInterest}
          value={fmtUsdCompact(detail.oi_usd)}
          sub={o.oiSplit(fmtBtc(detail.call_oi), fmtBtc(detail.put_oi))}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
        <div>
          <h3 className="text-sm font-semibold">{o.oiByStrike}</h3>
          <p className="text-xs text-zinc-500">{o.oiByStrikeHint}</p>
        </div>
        <div className="flex gap-1 text-xs">
          {RANGES.map((r) => (
            <Link
              key={r}
              href={optionsHref(current, { range: r })}
              scroll={false}
              aria-current={current.range === r ? "true" : undefined}
              className={`rounded-full px-3 py-1 ${
                current.range === r ? "bg-white/15 text-white" : "text-zinc-400 hover:text-white"
              }`}
            >
              {o[r]}
            </Link>
          ))}
        </div>
      </div>

      {hasOi && strikes.length > 0 ? (
        <>
          <Legend
            items={[
              { label: o.calls, color: COLORS.call },
              { label: o.puts, color: COLORS.put },
              { label: o.priceLine, color: COLORS.price },
              { label: o.maxPain, color: COLORS.maxPain, dashed: true },
            ]}
          />
          <OiByStrikeChart
            strikes={strikes}
            spot={spot}
            maxPain={detail.max_pain}
            labels={{ calls: o.calls, puts: o.puts, price: o.priceLine, maxPain: o.maxPain }}
            fmtStrike={fmtStrike}
          />
        </>
      ) : (
        <Notice>{o.noOi}</Notice>
      )}
    </Panel>
  );
}

function Mini({
  label,
  value,
  sub,
  hint,
  color,
}: {
  label: string;
  value: string;
  sub?: string;
  hint?: string;
  color?: string;
}) {
  return (
    <div className="rounded-lg bg-white/[0.03] px-3 py-2">
      <p className="text-[11px] text-zinc-400" title={hint}>
        {label}
        {hint && <span className="ml-1 cursor-help text-zinc-600">ⓘ</span>}
      </p>
      <p className="text-lg font-semibold tabular-nums" style={color ? { color } : undefined}>
        {value}
      </p>
      {sub && <p className="text-[11px] text-zinc-500">{sub}</p>}
    </div>
  );
}

function SmilePanel({
  detail,
  range,
  lang,
  t,
}: {
  detail: ExpiryDetail;
  range: OptionsParams["range"];
  lang: Lang;
  t: T;
}) {
  const o = t.opt;
  const spot = detail.underlying_price;
  const points = detail.strikes
    .filter((s) => s.iv !== null && inRange(s.strike, spot, range, detail.max_pain))
    .map((s) => ({ x: s.strike, y: s.iv, title: `${o.strike} ${fmtStrike(s.strike)}\nIV ${s.iv}%` }));
  return (
    <Panel title={`${o.smile} · ${fmtExpiry(detail.expiry, lang)}`} hint={o.smileHint}>
      <Legend
        items={[
          { label: "IV", color: COLORS.call },
          { label: o.priceLine, color: COLORS.price },
        ]}
      />
      {points.length > 1 && (
        <LineChart
          series={[{ label: "IV", color: COLORS.call, points }]}
          xFmt={fmtStrike}
          yFmt={(y) => `${Math.round(y)}%`}
          vLines={[{ x: spot, color: COLORS.price }]}
        />
      )}
    </Panel>
  );
}

function TermPanel({
  expiries,
  selected,
  lang,
  t,
}: {
  expiries: ExpirySummary[];
  selected: string;
  lang: Lang;
  t: T;
}) {
  const o = t.opt;
  const points = expiries
    .filter((e) => e.atm_iv !== null)
    .map((e) => ({
      x: Math.sqrt(e.days_to_expiry), // square-root scale so near expiries are not squashed
      y: e.atm_iv,
      title: `${fmtExpiry(e.expiry, lang)} · ${o.daysLeft(e.days_to_expiry)}\n${o.atmIv}: ${e.atm_iv}%`,
    }));
  const sel = expiries.find((e) => e.expiry === selected);
  return (
    <Panel title={o.term} hint={o.termHint}>
      <Legend
        items={[
          { label: o.atmIv, color: COLORS.price },
          { label: fmtExpiry(selected, lang), color: COLORS.maxPain, dashed: true },
        ]}
      />
      {points.length > 1 && (
        <LineChart
          series={[{ label: o.atmIv, color: COLORS.price, points }]}
          xFmt={(x) => `${Math.round(x * x)}d`}
          yFmt={(y) => `${Math.round(y)}%`}
          vLines={sel ? [{ x: Math.sqrt(sel.days_to_expiry), color: COLORS.maxPain, dashed: true }] : []}
        />
      )}
    </Panel>
  );
}

function Glossary({ t }: { t: T }) {
  return (
    <details className="rounded-xl border border-white/10 p-4 text-sm">
      <summary className="cursor-pointer font-medium text-zinc-300">{t.opt.glossaryTitle}</summary>
      <dl className="mt-3 space-y-2">
        {t.opt.glossary.map(([term, text]) => (
          <div key={term}>
            <dt className="font-medium text-zinc-200">{term}</dt>
            <dd className="text-zinc-400">{text}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}
