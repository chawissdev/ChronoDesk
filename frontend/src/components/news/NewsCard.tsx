import { dict, type Lang } from "@/lib/i18n";
import type { Story } from "@/lib/news";

const DOT: Record<string, string> = {
  bullish: "bg-emerald-400",
  bearish: "bg-rose-400",
  neutral: "bg-zinc-500",
};

const timeFmt = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Asia/Bangkok",
});

function words(s: string): Set<string> {
  return new Set(s.toLowerCase().match(/[a-z0-9$%.]+/g) ?? []);
}

// True when two texts share at least 80% of their words.
function nearlySame(a: string, b: string): boolean {
  const wa = words(a);
  const wb = words(b);
  const shared = [...wa].filter((w) => wb.has(w)).length;
  return shared / Math.max(wa.size, wb.size, 1) >= 0.8;
}

// One story card. Shows only the headline, our own AI summary and links to
// the publishers: never the publisher's text.
export default function NewsCard({
  story,
  lang,
  now,
}: {
  story: Story;
  lang: Lang;
  now: number;
}) {
  const t = dict[lang];
  const thai = lang === "th";
  const title = (thai && story.title_th) || story.title;
  // Some feeds give only a headline; then the AI "summary" just repeats it.
  const sameAsTitle = !!story.summary && nearlySame(story.summary, story.title);
  const summary = sameAsTitle ? null : (thai && story.summary_th) || story.summary;
  const showOriginal = thai && story.title_th;
  const mins = Math.max(0, Math.round((now - Date.parse(story.published_at)) / 60000));
  // Other publishers of the same story, one link each.
  const lead = story.sources[0]?.source;
  const others = story.sources.filter(
    (s, i, all) => s.source !== lead && all.findIndex((x) => x.source === s.source) === i,
  );
  const sentiment = story.sentiment ?? "neutral";

  return (
    <article className="rounded-xl border border-white/10 p-5 transition-colors hover:border-white/20">
      <div className="mb-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-zinc-500">
        <span
          className={`inline-block h-2 w-2 rounded-full ${DOT[sentiment]}`}
          title={t.sentiment[sentiment]}
        />
        <span className="text-zinc-300">{story.sources[0]?.source}</span>
        <span>·</span>
        <time dateTime={story.published_at} title={`${timeFmt.format(new Date(story.published_at))} (UTC+7)`}>
          {t.ago(mins)}
        </time>
        {story.source_count > 1 && (
          <span className="rounded bg-amber-400/15 px-1.5 py-0.5 text-amber-300">
            {t.nSources(story.source_count)}
          </span>
        )}
      </div>

      <h2 className="text-base font-semibold leading-snug">
        <a
          href={story.url}
          target="_blank"
          rel="noopener noreferrer"
          className="hover:text-blue-300"
        >
          {title}
        </a>
      </h2>
      {showOriginal && <p className="mt-0.5 text-xs text-zinc-500">{story.title}</p>}

      {summary ? (
        <p className="mt-2 text-sm leading-relaxed text-zinc-300">{summary}</p>
      ) : (
        !story.summary && <p className="mt-2 text-sm italic text-zinc-500">{t.pending}</p>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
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
          <span className="ml-auto text-zinc-500">
            {t.alsoOn}{" "}
            {others.map((s, i) => (
              <span key={s.url}>
                {i > 0 && ", "}
                <a
                  href={s.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-zinc-400 underline-offset-2 hover:text-white hover:underline"
                >
                  {s.source}
                </a>
              </span>
            ))}
          </span>
        )}
      </div>
    </article>
  );
}
