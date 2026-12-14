import { Suspense } from "react";
import OptionsDesk from "@/components/options/OptionsDesk";
import FeatureHeader from "@/components/FeatureHeader";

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
      <FeatureHeader href="/options" />
      <Suspense fallback={<DeskSkeleton />}>
        <OptionsDesk searchParams={searchParams} />
      </Suspense>
    </section>
  );
}
