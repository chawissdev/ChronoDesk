import { citeParts, type BriefExpiry, type BriefOptions, type BriefStory } from "@/lib/brief";
import { dict, type Lang } from "@/lib/i18n";
import {
  fmtBtc,
  fmtExpiry,
  fmtPct,
  fmtSigned,
  fmtTime,
  fmtUsd,
  fmtUsdCompact,
} from "@/lib/options";

type T = (typeof dict)[Lang];

// A sentence with its [n] marks turned into small links to the story below.
// The link's tooltip shows the story's title.
export function Cited({ text, titleOf }: { text: string; titleOf: (n: number) => string | undefined }) {
  return (
    <>
      {citeParts(text).map((part, i) =>
        typeof part === "number" ? (
          <a
            key={i}
            href={`#story-${part}`}
            title={titleOf(part)}
            className="mx-0.5 inline-block rounded bg-emerald-400/15 px-1.5 align-[1px] font-mono text-[11px] text-emerald-300 hover:bg-emerald-400/30"
          >
            {part}
          </a>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

// One top story: our title and AI summary, plus links to the publishers.
// Never the publisher's own text.
export function StoryItem({ story, lang, t }: { story: BriefStory; lang: Lang; t: T }) {
  const thai = lang === "th";
  const title = (thai && story.title_th) || story.title;
  const summary = (thai && story.summary_th) || story.summary;
  const lead = story.sources[0];
  const others = story.sources.filter(
    (s, i, all) => s.source !== lead?.source && all.findIndex((x) => x.source === s.source) === i,
  );
  return (
    <li id={`story-${story.n}`} className="scroll-mt-6 rounded-xl border border-white/10 p-4 target:border-emerald-400/50">
      <div className="flex gap-3">
        <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-400/15 font-mono text-xs text-emerald-300">
          {story.n}
        </span>
        <div className="min-w-0 space-y-1.5">
          <h4 className="font-semibold leading-snug">
            <a href={story.url} target="_blank" rel="noopener noreferrer" className="hover:text-emerald-300">
              {title}
            </a>
          </h4>
          {thai && story.title_th && <p className="text-xs text-zinc-500">{story.title}</p>}
          {summary && <p className="text-sm leading-relaxed text-zinc-300">{summary}</p>}
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-zinc-500">
            {lead && (
              <a href={lead.url} target="_blank" rel="noopener noreferrer" className="text-zinc-300 hover:underline">
                {lead.source}
              </a>
            )}
            <span>· {fmtTime(story.published_at, lang)}</span>
            {story.coins.map((c) => (
              <span key={c} className="rounded bg-blue-500/15 px-1.5 py-0.5 font-mono text-blue-300">
                {c}
              </span>
            ))}
            {story.event_type && story.event_type !== "other" && (
              <span className="rounded bg-white/5 px-1.5 py-0.5 text-zinc-400">
                {t.event[story.event_type] ?? story.event_type}
              </span>
            )}
            {others.length > 0 && (
              <span>
                · {t.alsoOn}{" "}
                {others.map((s, i) => (
                  <span key={s.url}>
                    {i > 0 && ", "}
                    <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-zinc-400 hover:text-white hover:underline">
                      {s.source}
                    </a>
                  </span>
                ))}
              </span>
            )}
          </div>
        </div>
      </div>
    </li>
  );
}

// Options numbers come straight from the stored snapshot, never from model text.
export function BriefOptionsCard({ options: o, lang, t }: { options: BriefOptions | null; lang: Lang; t: T }) {
  const b = t.brief;
  if (!o) {
    return (
      <section className="rounded-xl border border-dashed border-white/15 p-4 text-sm text-zinc-400">
        <h3 className="mb-1 font-semibold text-zinc-200">{b.options}</h3>
        {b.optionsNone}
      </section>
    );
  }
  const hours = o.baseline_at
    ? Math.round((Date.parse(o.snapshot_at) - Date.parse(o.baseline_at)) / 3_600_000)
    : null;
  const vs = hours ? b.vsHours(hours) : t.opt.noBaseline;
  const oiChange =
    o.call_oi_change !== null && o.put_oi_change !== null ? o.call_oi_change + o.put_oi_change : null;

  return (
    <section className="space-y-3 rounded-xl border border-white/10 bg-white/[0.02] p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold">{b.options}</h3>
        <span className="text-xs text-zinc-500">Deribit · {fmtTime(o.snapshot_at, lang)}</span>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Num
          label={t.opt.price}
          value={fmtUsd(o.spot)}
          sub={o.spot_change_pct !== null ? `${fmtPct(o.spot_change_pct, 2)} ${vs}` : vs}
          tone={o.spot_change_pct}
        />
        <Num
          label={t.opt.pcr}
          value={o.put_call_ratio?.toFixed(2) ?? "–"}
          sub={o.baseline_put_call_ratio !== null && hours ? `${o.baseline_put_call_ratio.toFixed(2)} ${vs}` : undefined}
        />
        <Num
          label={t.opt.oiChange}
          value={oiChange === null ? "–" : `${fmtSigned(oiChange)} BTC`}
          sub={
            oiChange === null
              ? vs
              : `${t.opt.calls} ${fmtSigned(o.call_oi_change!)} · ${t.opt.puts} ${fmtSigned(o.put_oi_change!)}`
          }
          tone={oiChange}
        />
        <Num
          label={t.opt.openInterest}
          value={fmtUsdCompact(o.oi_usd)}
          sub={t.opt.oiSplit(fmtBtc(o.call_oi), fmtBtc(o.put_oi))}
        />
      </div>
      <div className="grid gap-2 text-xs text-zinc-400 sm:grid-cols-2">
        <ExpiryLine label={b.nearest} e={o.nearest} lang={lang} t={t} />
        {o.biggest && o.biggest.expiry !== o.nearest?.expiry && (
          <ExpiryLine label={b.biggest} e={o.biggest} lang={lang} t={t} />
        )}
      </div>
      <p className="text-xs text-zinc-500">{t.opt.disclaimer}</p>
    </section>
  );
}

function ExpiryLine({ label, e, lang, t }: { label: string; e: BriefExpiry | null; lang: Lang; t: T }) {
  if (!e) return null;
  return (
    <p className="rounded-lg bg-white/[0.03] px-3 py-2">
      <span className="text-zinc-300">
        {label} {fmtExpiry(e.expiry, lang)}
      </span>{" "}
      · {t.opt.daysLeft(e.days_to_expiry)}
      {e.max_pain !== null && ` · ${t.opt.maxPain} ${fmtUsd(e.max_pain)}`}
      {e.atm_iv !== null && ` · ${t.opt.atmIv} ${e.atm_iv.toFixed(1)}%`}
    </p>
  );
}

function Num({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: number | null }) {
  const color = !tone ? "" : tone > 0 ? "text-emerald-300" : "text-rose-300";
  return (
    <div className="rounded-lg bg-white/[0.03] p-3">
      <p className="text-xs text-zinc-500">{label}</p>
      <p className={`mt-0.5 text-lg font-semibold tabular-nums ${color}`}>{value}</p>
      {sub && <p className="mt-0.5 text-xs text-zinc-500">{sub}</p>}
    </div>
  );
}
