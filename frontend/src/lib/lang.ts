import { cookies } from "next/headers";
import { isLang, type Lang } from "@/lib/i18n";

// Reads the visitor's language. Call it inside a <Suspense> boundary:
// cookies are per-request data.
export async function getLang(): Promise<Lang> {
  const value = (await cookies()).get("lang")?.value;
  return isLang(value) ? value : "en";
}
