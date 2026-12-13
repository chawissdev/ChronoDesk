import { Suspense } from "react";
import BriefDesk from "@/components/brief/BriefDesk";
import { features } from "@/lib/features";

const feature = features[3];

function BriefSkeleton() {
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_16rem]" aria-busy>
      <div className="space-y-4">
        <div className="h-4 w-64 animate-pulse rounded bg-white/5" />
        <div className="h-10 animate-pulse rounded-lg bg-white/5" />
        <div className="h-40 animate-pulse rounded-xl bg-white/5" />
        <div className="h-32 animate-pulse rounded-xl bg-white/5" />
      </div>
      <div className="space-y-2">
        {Array.from({ length: 5 }, (_, i) => (
          <div key={i} className="h-14 animate-pulse rounded-lg bg-white/5" />
        ))}
      </div>
    </div>
  );
}

export default function BriefPage({ searchParams }: PageProps<"/brief">) {
  return (
    <section className="space-y-6">
      <div className={`rounded-2xl bg-linear-to-r ${feature.accent} p-6 text-white`}>
        <h1 className="text-3xl font-semibold">Morning {feature.name}</h1>
        <p className="mt-1 opacity-90">{feature.summary}</p>
      </div>
      <Suspense fallback={<BriefSkeleton />}>
        <BriefDesk searchParams={searchParams} />
      </Suspense>
    </section>
  );
}
