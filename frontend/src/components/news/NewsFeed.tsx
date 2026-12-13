import LangToggle from "@/components/LangToggle";
import NewsCard from "@/components/news/NewsCard";
import NewsFilters from "@/components/news/NewsFilters";
import { dict } from "@/lib/i18n";
import { getLang } from "@/lib/lang";
import { fetchCoins, fetchStories, parseFilters, requestTime } from "@/lib/news";

// The per-request part of /news: reads the filters and language, then loads
// stories from the backend. Render it inside <Suspense>.
export default async function NewsFeed({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [sp, lang] = await Promise.all([searchParams, getLang()]);
  const t = dict[lang];
  const filters = parseFilters(sp);

  const [stories, coins] = await Promise.all([
    fetchStories(filters).catch(() => null),
    fetchCoins(filters.hours).catch(() => []),
  ]);
  const now = requestTime();

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between gap-4">
        <NewsFilters filters={filters} coins={coins} lang={lang} />
        <LangToggle lang={lang} />
      </div>

      {stories === null ? (
        <div className="rounded-xl border border-rose-400/30 bg-rose-500/5 p-6 text-sm">
          <p className="font-medium text-rose-200">{t.offlineTitle}</p>
          <p className="mt-1 font-mono text-xs text-zinc-400">{t.offlineHint}</p>
        </div>
      ) : stories.length === 0 ? (
        <p className="rounded-xl border border-dashed border-white/15 p-8 text-center text-sm text-zinc-400">
          {t.noNews}
        </p>
      ) : (
        <>
          <p className="text-xs text-zinc-500">
            {t.stories(stories.length)} · {t.aiNote}
          </p>
          <div className="grid gap-3 md:grid-cols-2">
            {stories.map((s) => (
              <NewsCard key={s.id} story={s} lang={lang} now={now} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
