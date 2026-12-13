import type { Feature } from "@/lib/features";

export default function ComingSoon({
  feature,
  children,
}: {
  feature: Feature;
  children?: React.ReactNode;
}) {
  return (
    <section className="space-y-6">
      <div
        className={`rounded-2xl bg-linear-to-r ${feature.accent} p-6 text-white`}
      >
        <p className="text-sm opacity-80">{feature.weeks}</p>
        <h1 className="text-3xl font-semibold">{feature.name}</h1>
        <p className="mt-1 opacity-90">{feature.summary}</p>
      </div>
      <div className="rounded-xl border border-dashed border-white/20 p-8 text-zinc-400">
        {children ?? "Coming soon."}
      </div>
    </section>
  );
}
