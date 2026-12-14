import { Suspense } from "react";
import AskChat from "@/components/ask/AskChat";
import FeatureHeader from "@/components/FeatureHeader";
import { getLang } from "@/lib/lang";

// Reads the language cookie (per-request data), so it renders inside <Suspense>.
async function AskForLang() {
  return <AskChat lang={await getLang()} />;
}

export default function AskPage() {
  return (
    <section className="space-y-6">
      <FeatureHeader href="/ask" />
      <Suspense fallback={<div className="h-48 animate-pulse rounded-2xl bg-white/5" aria-busy />}>
        <AskForLang />
      </Suspense>
    </section>
  );
}
