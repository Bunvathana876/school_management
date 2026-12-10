import { AppShell } from "@/components/app-shell";
import { apiGet } from "@/lib/api";
import type { SessionInfo } from "@/lib/types";
import { getLocale } from "@/lib/locale";

/** Every page below needs a full Flask session; the API redirects otherwise. */
export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [{ user }, locale] = await Promise.all([apiGet<SessionInfo>("/session"), getLocale()]);
  return (
    <AppShell user={user} locale={locale}>{children}</AppShell>
  );
}
