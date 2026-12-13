import { Suspense } from "react";
import NewsFeed from "@/components/news/NewsFeed";
import { features } from "@/lib/features";

const feature = features[0];

function FeedSkeleton() {
  return (
    <div className="space-y-5" aria-busy>
      <div className="flex gap-2">
        {Array.from({ length: 6 }, (_, i) => (
          <div key={i} className="h-6 w-16 animate-pulse rounded-full bg-white/5" />
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {Array.from({ length: 6 }, (_, i) => (
          <div key={i} className="h-40 animate-pulse rounded-xl bg-white/5" />
        ))}
      </div>
    </div>
  );
}

export default function NewsPage({ searchParams }: PageProps<"/news">) {
  return (
    <section className="space-y-6">
      <div className={`rounded-2xl bg-linear-to-r ${feature.accent} p-6 text-white`}>
        <h1 className="text-3xl font-semibold">{feature.name}</h1>
        <p className="mt-1 opacity-90">{feature.summary}</p>
      </div>
      <Suspense fallback={<FeedSkeleton />}>
        <NewsFeed searchParams={searchParams} />
      </Suspense>
    </section>
  );
}
