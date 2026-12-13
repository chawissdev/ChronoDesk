import Link from "next/link";
import { features } from "@/lib/features";

export default function Home() {
  return (
    <div className="space-y-10">
      <section className="space-y-3">
        <h1 className="text-4xl font-semibold tracking-tight">
          Chrono<span className="text-amber-400">Desk</span>
        </h1>
        <p className="max-w-2xl text-lg text-zinc-400">
          Trading research is scattered across many sites. ChronoDesk brings
          crypto news, BTC options data and an AI research assistant into one
          place, and remembers when everything happened.
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        {features.map((f, i) => (
          <Link
            key={f.href}
            href={f.href}
            className="group rounded-2xl border border-white/10 p-6 transition-colors hover:border-white/30"
          >
            <div
              className={`mb-4 h-1.5 w-16 rounded-full bg-linear-to-r ${f.accent}`}
            />
            <p className="text-xs text-zinc-500">
              Feature {i + 1} · {f.weeks}
            </p>
            <h2 className="text-xl font-semibold group-hover:text-white">
              {f.name}
            </h2>
            <p className="mt-1 text-sm text-zinc-400">{f.summary}</p>
          </Link>
        ))}
      </section>
    </div>
  );
}
