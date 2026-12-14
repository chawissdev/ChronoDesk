import type { ReactNode } from "react";
import { dict, type Lang } from "@/lib/i18n";
import { formatDay, formatWindow, type AskResponse } from "@/lib/ask";

// Turns "BTC fell [1][2]." into text with small links to the numbered sources.
function withCitations(text: string, prefix: string): ReactNode[] {
  return text.split(/(\[\d{1,2}\])/g).map((part, i) => {
    const m = part.match(/^\[(\d{1,2})\]$/);
    if (!m) return part;
    return (
      <a
        key={i}
        href={`#${prefix}-${m[1]}`}
        className="mx-0.5 inline-block rounded bg-purple-500/20 px-1 align-super text-[10px] font-semibold leading-tight text-purple-200 no-underline hover:bg-purple-500/40"
      >
        {m[1]}
      </a>
    );
  });
}

// One answer: the text with [n] links, the time window used, dated facts from the
// graph and the sources (title, source, date and link only, never publisher text).
// `anchor` makes the [n] links unique when several answers are on the page.
export default function AskAnswer({ result, lang, anchor }: { result: AskResponse; lang: Lang; anchor: string }) {
  const t = dict[lang].ask;
  const thai = lang === "th";
  const prefix = `${anchor}-src`;
  const range = formatWindow(result.window, lang);

  return (
    <article className="space-y-4 rounded-xl border border-white/10 p-5">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-full bg-purple-500/15 px-2.5 py-1 text-purple-200">
          {t.window}: {range ?? t.windowSource.none}
          <span className="text-purple-300/70"> · {t.windowSource[result.window.source]}</span>
        </span>
        {result.mode !== "vanilla" && <span className="text-zinc-500">{t.articlesInWindow(result.window_articles)}</span>}
        <span className="rounded bg-white/5 px-1.5 py-0.5 text-zinc-400">{t.modes[result.mode][0]}</span>
        <span className="ml-auto text-zinc-500">{t.took(result.timings.total)}</span>
      </div>

      {result.standalone_question && (
        <p className="text-xs text-zinc-500">
          {t.understoodAs}: <span className="text-zinc-300">“{result.standalone_question}”</span>
        </p>
      )}

      <div className="whitespace-pre-line text-[15px] leading-relaxed text-zinc-100">
        {withCitations(result.answer, prefix)}
      </div>

      {result.facts.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-zinc-500">{t.facts}</h3>
          <ol className="space-y-1 border-l border-white/10 pl-4 text-sm">
            {result.facts.map((f, i) => (
              <li key={i} className="relative text-zinc-300">
                <span className="absolute -left-[21px] top-2 h-2 w-2 rounded-full bg-purple-400/70" />
                <span className="mr-2 font-mono text-xs text-zinc-500">{f.date}</span>
                {f.text}
                {f.n !== null && withCitations(` [${f.n}]`, prefix)}
              </li>
            ))}
          </ol>
        </div>
      )}

      {result.sources.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-zinc-500">{t.sources}</h3>
          <ol className="space-y-2">
            {result.sources.map((s) => {
              const title = (thai && s.title_th) || s.title;
              return (
                <li
                  key={s.n}
                  id={`${prefix}-${s.n}`}
                  className={`flex gap-3 rounded-lg p-2 text-sm target:bg-purple-500/10 ${s.cited ? "" : "opacity-60"}`}
                >
                  <span className="mt-0.5 h-5 min-w-5 rounded bg-white/10 text-center text-xs leading-5 text-zinc-300">{s.n}</span>
                  <div className="min-w-0">
                    <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-medium hover:text-purple-300">
                      {title}
                    </a>
                    {thai && s.title_th && <p className="text-xs text-zinc-500">{s.title}</p>}
                    <p className="mt-0.5 flex flex-wrap gap-x-2 text-xs text-zinc-500">
                      <span className="text-zinc-400">{s.source}</span>
                      <time dateTime={s.published_at}>{formatDay(s.published_at, lang)}</time>
                      {s.coins.map((c) => (
                        <span key={c} className="font-mono text-blue-300">{c}</span>
                      ))}
                      {!s.cited && <span>· {t.notCited}</span>}
                      {s.also.length > 0 && (
                        <span>
                          · {dict[lang].alsoOn}{" "}
                          {s.also.map((a, i) => (
                            <span key={a.url}>
                              {i > 0 && ", "}
                              <a href={a.url} target="_blank" rel="noopener noreferrer" className="text-zinc-400 hover:text-white hover:underline">
                                {a.source}
                              </a>
                            </span>
                          ))}
                        </span>
                      )}
                    </p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}

      {result.related.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="text-zinc-500">{t.related}:</span>
          {result.related.map((r) => (
            <span key={r.name} className="rounded bg-white/5 px-1.5 py-0.5 text-zinc-300">
              {r.name}
              <span className="ml-1 text-zinc-500">{r.count}</span>
            </span>
          ))}
        </div>
      )}
    </article>
  );
}
