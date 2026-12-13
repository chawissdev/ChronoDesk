"use server";

import { cookies } from "next/headers";
import { refresh } from "next/cache";
import { isLang } from "@/lib/i18n";

// Saves the chosen language for a year and re-renders the current page.
export async function setLang(formData: FormData) {
  const lang = formData.get("lang");
  if (!isLang(lang)) return;
  (await cookies()).set("lang", lang, {
    maxAge: 60 * 60 * 24 * 365,
    sameSite: "lax",
    path: "/",
  });
  refresh();
}
