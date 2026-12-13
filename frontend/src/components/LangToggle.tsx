import { setLang } from "@/app/actions";
import type { Lang } from "@/lib/i18n";

// Two buttons, EN and TH. Works without JavaScript: a plain form posts to a
// Server Action that stores the "lang" cookie.
export default function LangToggle({ lang }: { lang: Lang }) {
  return (
    <form action={setLang} className="flex rounded-md border border-white/15 p-0.5 text-xs">
      {(["en", "th"] as const).map((l) => (
        <button
          key={l}
          type="submit"
          name="lang"
          value={l}
          aria-pressed={lang === l}
          className={`rounded px-2.5 py-1 font-medium transition-colors ${
            lang === l ? "bg-white/15 text-white" : "text-zinc-400 hover:text-white"
          }`}
        >
          {l.toUpperCase()}
        </button>
      ))}
    </form>
  );
}
