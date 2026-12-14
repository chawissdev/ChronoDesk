import Link from "next/link";
import type { ReactNode } from "react";
import { BriefOptionsCard, Cited, StoryItem } from "@/components/brief/parts";
import {
  fetchBrief,
  fetchBriefs,
  fetchLatestBrief,
  fmtDay,
  parseDay,
  type Brief,
  type BriefListItem,
} from "@/lib/brief";
import { dict, type Lang } from "@/lib/i18n";
import { getLang } from "@/lib/lang";
import { fmtTime } from "@/lib/options";

type T = (typeof dict)[Lang];

// The per-request part of /brief: reads ?date= and the language, loads that
// day's brief (or the latest) and the archive. Render it inside <Suspense>.
export default async function BriefDesk({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [sp, lang] = await Promise.all([searchParams, getLang()]);
  const t = dict[lang];
  const day = parseDay(sp.date);

  const [brief, list] = await Promise.all([
    (day ? fetchBrief(day) : fetchLatestBrief()).catch((e: Error) =>
      e.message.endsWith("404") ? ("missing" as const) : ("offline" as const),
    ),
    fetchBriefs(60).catch(() => null),
  ]);
  if (brief === "offline" || list === null) return <Offline t={t} />;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_16rem]">
      <div className="min-w-0">
        {brief === "missing" ? (
          <Notice>{day ? t.brief.missing : t.brief.none}</Notice>
        ) : (
          <BriefView brief={brief} lang={lang} t={t} />
        )}
      </div>
      <Archive
        list={list}
        current={brief === "missing" ? day : brief.date}
        lang={lang}
        t={t}
      />
    </div>
  );
}

function BriefView({ brief, lang, t }: { brief: Brief; lang: Lang; t: T }) {
  const b = t.brief;
  const c = brief.checks;
  const byN = new Map(brief.stories.map((s) => [s.n, s]));
  const titleOf = (n: number) => {
    const s = byN.get(n);
    return s ? (lang === "th" && s.title_th) || s.title : undefined;
  };

  return (
    <article className="space-y-6">
      <header className="space-y-2">
        <p className="text-xs text-zinc-500">
          {b.covers(fmtTime(brief.window.start, lang), fmtTime(brief.window.end, lang))} ·{" "}
          {b.written(fmtTime(brief.generated_at, lang))}
        </p>
        <h2 className="text-sm font-medium uppercase tracking-wide text-emerald-300">
          {b.title(fmtDay(brief.date, lang))}
        </h2>
        <p className="text-2xl font-semibold leading-snug">{brief.headline[lang]}</p>
        {!brief.complete && <Banner tone="amber">{b.partial(fmtTime(brief.window.end, lang))}</Banner>}
        {brief.status === "no_ai" && <Banner tone="amber">{b.noAi}</Banner>}
        {brief.status === "no_news" && <Banner tone="zinc">{b.noNews}</Banner>}
      </header>

      {brief.overview.length > 0 && (
        <section className="rounded-xl border border-emerald-400/20 bg-emerald-500/[0.04] p-5">
          <h3 className="mb-3 text-sm font-semibold text-emerald-200">{b.overview}</h3>
          <ul className="space-y-2.5 text-[15px] leading-relaxed text-zinc-200">
            {brief.overview.map((o, i) => (
              <li key={i} className="flex gap-2">
                <span className="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
                <span>
                  <Cited text={o[lang]} titleOf={titleOf} />
                </span>
              </li>
            ))}
          </ul>
          {brief.status === "ok" && (
            <div className="mt-4 flex flex-wrap gap-2 text-xs">
              <Chip tone="emerald">
                ✓{" "}
                {c.numbers_checked > 0
                  ? b.checked(c.numbers_verified, c.numbers_checked)
                  : b.noNumbers}
              </Chip>
              {c.dropped.length > 0 && <Chip tone="amber">{b.dropped(c.dropped.length)}</Chip>}
              {lang === "th" && c.thai_fallbacks > 0 && (
                <Chip tone="zinc">{b.thaiFallback(c.thai_fallbacks)}</Chip>
              )}
            </div>
          )}
          {c.dropped.length > 0 && (
            <details className="mt-3 text-xs text-zinc-500">
              <summary className="cursor-pointer hover:text-zinc-300">{b.droppedTitle}</summary>
              <ul className="mt-2 space-y-1">
                {c.dropped.map((d, i) => (
                  <li key={i}>
                    <span className="line-through">{d.text}</span>{" "}
                    <span className="text-amber-300/80">({d.reason})</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </section>
      )}

      <BriefOptionsCard options={brief.options} lang={lang} t={t} />

      {brief.stories.length > 0 && (
        <section className="space-y-3">
          <div>
            <h3 className="text-sm font-semibold">{b.stories}</h3>
            <p className="text-xs text-zinc-500">{b.storiesHint}</p>
          </div>
          <ol className="space-y-3">
            {brief.stories.map((s) => (
              <StoryItem key={s.n} story={s} lang={lang} t={t} />
            ))}
          </ol>
        </section>
      )}

      {brief.facts.length > 0 && (
        <section className="space-y-2">
          <div>
            <h3 className="text-sm font-semibold">{b.facts}</h3>
            {lang === "th" && brief.facts.some((f) => !f.text_th) && (
              <p className="text-xs text-zinc-500">{b.factsHint}</p>
            )}
          </div>
          <ol className="relative space-y-2 border-l border-white/10 pl-4 text-sm">
            {brief.facts.map((f, i) => (
              <li key={i} className="relative" lang={lang === "th" && f.text_th ? "th" : "en"}>
                <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-emerald-400/70" />
                <span className="font-mono text-xs text-zinc-500">{fmtDay(f.date, lang, false)}</span>{" "}
                <span className="text-zinc-300">{(lang === "th" && f.text_th) || f.text}</span>{" "}
                <a href={`#story-${f.n}`} className="text-xs text-emerald-300 hover:underline">
                  [{f.n}]
                </a>
              </li>
            ))}
          </ol>
        </section>
      )}

      <footer className="space-y-2 text-xs text-zinc-500">
        <p>
          {b.from(brief.stats.stories, brief.stats.articles)}
          {brief.duration_s ? ` · ${b.took(brief.duration_s)}` : ""}
          {brief.models ? ` · ${brief.models.writer} + ${brief.models.translator}` : ""}
        </p>
        <p className="rounded-lg border border-white/10 bg-white/[0.02] p-3 text-zinc-400">
          {brief.disclaimer[lang]}
        </p>
      </footer>
    </article>
  );
}

function Archive({
  list,
  current,
  lang,
  t,
}: {
  list: BriefListItem[];
  current?: string;
  lang: Lang;
  t: T;
}) {
  return (
    <aside className="space-y-2 lg:sticky lg:top-6 lg:self-start">
      <h3 className="text-sm font-semibold">{t.brief.archive}</h3>
      {list.length === 0 ? (
        <p className="text-xs text-zinc-500">{t.brief.archiveEmpty}</p>
      ) : (
        <ul className="space-y-1">
          {list.map((item, i) => {
            const active = item.date === current;
            return (
              <li key={item.date}>
                <Link
                  href={i === 0 ? "/brief" : `/brief?date=${item.date}`}
                  aria-current={active ? "page" : undefined}
                  className={`block rounded-lg border px-3 py-2 transition-colors ${
                    active
                      ? "border-emerald-400/40 bg-emerald-500/10"
                      : "border-transparent hover:border-white/10 hover:bg-white/[0.03]"
                  }`}
                >
                  <span className="flex items-center gap-2 text-xs text-zinc-400">
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        item.status === "ok" ? "bg-emerald-400" : "bg-amber-400"
                      }`}
                    />
                    {fmtDay(item.date, lang)}
                    {i === 0 && <span className="text-emerald-300">· {t.brief.latest}</span>}
                    {!item.complete && <span className="text-amber-300">· {t.brief.early}</span>}
                  </span>
                  <span className="mt-0.5 line-clamp-2 text-sm leading-snug text-zinc-200">
                    {item.headline?.[lang] ?? item.headline?.en}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </aside>
  );
}

const TONES = {
  amber: "border-amber-400/30 bg-amber-500/10 text-amber-200",
  emerald: "border-emerald-400/30 bg-emerald-500/10 text-emerald-200",
  zinc: "border-white/10 bg-white/5 text-zinc-300",
};

function Banner({ tone, children }: { tone: keyof typeof TONES; children: ReactNode }) {
  return <p className={`rounded-lg border px-3 py-2 text-sm ${TONES[tone]}`}>{children}</p>;
}

function Chip({ tone, children }: { tone: keyof typeof TONES; children: ReactNode }) {
  return <span className={`rounded-full border px-2.5 py-1 ${TONES[tone]}`}>{children}</span>;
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
