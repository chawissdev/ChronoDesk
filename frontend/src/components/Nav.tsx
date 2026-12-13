"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { features } from "@/lib/features";

export default function Nav() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-10 border-b border-white/10 bg-background/80 backdrop-blur">
      <nav className="mx-auto flex max-w-6xl items-center gap-6 px-6 py-4">
        <Link href="/" className="text-lg font-semibold tracking-tight">
          Chrono<span className="text-amber-400">Desk</span>
        </Link>
        <ul className="flex gap-1 text-sm">
          {features.map((f) => {
            const active = pathname.startsWith(f.href);
            return (
              <li key={f.href}>
                <Link
                  href={f.href}
                  className={`rounded-md px-3 py-1.5 transition-colors ${
                    active
                      ? "bg-white/10 text-white"
                      : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {f.name}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
