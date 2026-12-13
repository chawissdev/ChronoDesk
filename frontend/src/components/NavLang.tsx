import LangToggle from "@/components/LangToggle";
import { getLang } from "@/lib/lang";

// The EN/TH switch in the top bar. Reads the cookie, so the layout renders it
// inside <Suspense>; the rest of the bar stays static.
export default async function NavLang() {
  return <LangToggle lang={await getLang()} />;
}

export function NavLangFallback() {
  return <div className="h-7 w-[74px] rounded-md border border-white/15" aria-hidden />;
}
