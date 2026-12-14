import Link from "next/link";
import { Suspense } from "react";
import { features } from "@/lib/features";
import type { Lang } from "@/lib/i18n";
import { getLang } from "@/lib/lang";

const intro: Record<Lang, { lead: string; feature: (n: number) => string }> = {
  en: {
    lead: "Trading research is scattered across many sites. ChronoDesk brings crypto news, BTC options data and an AI research assistant into one place, and remembers when everything happened.",
    feature: (n) => `Feature ${n}`,
  },
  th: {
    lead: "ข้อมูลสำหรับเทรดกระจายอยู่หลายเว็บ ChronoDesk รวมข่าวคริปโต ข้อมูลออปชัน BTC และผู้ช่วยค้นข่าวด้วย AI ไว้ในที่เดียว และจำได้ว่าแต่ละเรื่องเกิดขึ้นเมื่อไร",
    feature: (n) => `ฟีเจอร์ ${n}`,
  },
};

// Reads the language cookie, so it renders inside <Suspense>.
async function HomeBody() {
  const lang = await getLang();
  const t = intro[lang];
  return (
    <>
      <p className="max-w-2xl text-lg text-zinc-400">{t.lead}</p>
      <section className="grid gap-4 sm:grid-cols-2">
        {features.map((f, i) => (
          <Link
            key={f.href}
            href={f.href}
            className="group rounded-2xl border border-white/10 p-6 transition-colors hover:border-white/30"
          >
            <div className={`mb-4 h-1.5 w-16 rounded-full bg-linear-to-r ${f.accent}`} />
            <p className="text-xs text-zinc-500">
              {t.feature(i + 1)} · {f.text[lang].weeks}
            </p>
            <h2 className="text-xl font-semibold group-hover:text-white">
              {f.text[lang].title}
            </h2>
            <p className="mt-1 text-sm text-zinc-400">{f.text[lang].summary}</p>
          </Link>
        ))}
      </section>
    </>
  );
}

function HomeFallback() {
  return (
    <div className="space-y-10" aria-busy>
      <div className="h-14 max-w-2xl animate-pulse rounded bg-white/5" />
      <div className="grid gap-4 sm:grid-cols-2">
        {features.map((f) => (
          <div key={f.href} className="h-36 animate-pulse rounded-2xl bg-white/5" />
        ))}
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <div className="space-y-10">
      <h1 className="text-4xl font-semibold tracking-tight">
        Chrono<span className="text-amber-400">Desk</span>
      </h1>
      <Suspense fallback={<HomeFallback />}>
        <div className="space-y-10">
          <HomeBody />
        </div>
      </Suspense>
    </div>
  );
}
