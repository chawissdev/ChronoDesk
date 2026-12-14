import { Suspense } from "react";
import NewsFeed from "@/components/news/NewsFeed";
import FeatureHeader from "@/components/FeatureHeader";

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
      <FeatureHeader href="/news" />
      <Suspense fallback={<FeedSkeleton />}>
        <NewsFeed searchParams={searchParams} />
      </Suspense>
    </section>
  );
}
