import { Suspense } from "react";
import OptionsDesk from "@/components/options/OptionsDesk";
import { features } from "@/lib/features";

const feature = features[1];

function DeskSkeleton() {
  return (
    <div className="space-y-6" aria-busy>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => (
          <div key={i} className="h-24 animate-pulse rounded-xl bg-white/5" />
        ))}
      </div>
      <div className="flex gap-2">
        {Array.from({ length: 8 }, (_, i) => (
          <div key={i} className="h-12 w-24 animate-pulse rounded-lg bg-white/5" />
        ))}
      </div>
      <div className="h-96 animate-pulse rounded-xl bg-white/5" />
    </div>
  );
}

export default function OptionsPage({ searchParams }: PageProps<"/options">) {
  return (
    <section className="space-y-6">
      <div className={`rounded-2xl bg-linear-to-r ${feature.accent} p-6 text-white`}>
        <h1 className="text-3xl font-semibold">BTC {feature.name}</h1>
        <p className="mt-1 opacity-90">{feature.summary}</p>
      </div>
      <Suspense fallback={<DeskSkeleton />}>
        <OptionsDesk searchParams={searchParams} />
      </Suspense>
    </section>
  );
}
