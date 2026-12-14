import { Suspense } from "react";
import { featureAt } from "@/lib/features";
import { getLang } from "@/lib/lang";

// The coloured card at the top of each feature page, in the visitor's language.
// The language comes from a cookie (per-request data), so the text renders inside
// <Suspense>; the fallback keeps the card's colour and size, without text, so Thai
// visitors never see an English flash.
async function HeaderText({ href }: { href: string }) {
  const t = featureAt(href).text[await getLang()];
  return (
    <>
      <h1 className="text-3xl font-semibold">{t.title}</h1>
      <p className="mt-1 opacity-90">{t.summary}</p>
    </>
  );
}

function HeaderTextFallback() {
  return (
    <div aria-hidden>
      <div className="h-9 w-48 rounded bg-white/20" />
      <div className="mt-2 h-6 max-w-xl rounded bg-white/15" />
    </div>
  );
}

export default function FeatureHeader({ href }: { href: string }) {
  return (
    <div className={`rounded-2xl bg-linear-to-r ${featureAt(href).accent} p-6 text-white`}>
      <Suspense fallback={<HeaderTextFallback />}>
        <HeaderText href={href} />
      </Suspense>
    </div>
  );
}
