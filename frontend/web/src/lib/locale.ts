import { cookies } from "next/headers";
import { LANGUAGE_COOKIE, translate, type Locale } from "@/lib/i18n";

export async function getLocale(): Promise<Locale> {
  return (await cookies()).get(LANGUAGE_COOKIE)?.value === "km" ? "km" : "en";
}

export async function getTranslator() {
  const locale = await getLocale();
  return { locale, tr: (english: string) => translate(locale, english) };
}
