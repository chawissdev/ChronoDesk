import { Suspense } from "react";
import AskChat from "@/components/ask/AskChat";
import { features } from "@/lib/features";
import { getLang } from "@/lib/lang";

const feature = features[2];

// Reads the language cookie (per-request data), so it renders inside <Suspense>.
async function AskForLang() {
  return <AskChat lang={await getLang()} />;
}

export default function AskPage() {
  return (
    <section className="space-y-6">
      <div className={`rounded-2xl bg-linear-to-r ${feature.accent} p-6 text-white`}>
        <h1 className="text-3xl font-semibold">{feature.name}</h1>
        <p className="mt-1 opacity-90">{feature.summary}</p>
      </div>
      <Suspense fallback={<div className="h-48 animate-pulse rounded-2xl bg-white/5" aria-busy />}>
        <AskForLang />
      </Suspense>
    </section>
  );
}
