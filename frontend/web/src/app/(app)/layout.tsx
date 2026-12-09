import { AppShell } from "@/components/app-shell";
import { apiGet } from "@/lib/api";
import type { SessionInfo } from "@/lib/types";

/** Every page below needs a full Flask session; the API redirects otherwise. */
export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user } = await apiGet<SessionInfo>("/session");
  return (
    <AppShell user={user}>{children}</AppShell>
  );
}
