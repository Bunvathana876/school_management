import { getTranslator } from "@/lib/locale";
import type { Metadata } from "next";
import { ShieldAlert } from "lucide-react";
import { apiGet } from "@/lib/api";
import { Card, PageHeader, Stat, ActionLink } from "@/components/ui";
import type { SuperMetrics } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const { tr } = await getTranslator();
  return { title: tr("Super Admin") };
}

const ROLE_LABELS: Record<string, string> = {
  super_admin: "Super admins",
  academic_admin: "Academic admins",
  teacher: "Teachers",
  student: "Students",
  parent: "Parents",
};

export default async function SuperDashboard() {
  const { locale, tr } = await getTranslator();
  const m = await apiGet<SuperMetrics>("/admin/super/metrics");
  return (
    <>
      <PageHeader
        locale={locale}
        title={tr("Security & accounts")}
        titleKh="សុវត្ថិភាព និងគណនី"
        description={tr("Account lifecycle and security review. Academic settings stay with the academic admin.")}
      >
        <ActionLink href="/admin/super/users/new">{tr("Create account")}</ActionLink>
      </PageHeader>

      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={tr("Total users")} value={m.total_users} />
        <Stat label={tr("Active")} value={m.active_users} />
        <Stat label={tr("MFA enabled")} value={m.mfa_users} />
        <Stat label={tr("Must reset password")} value={m.pending_password_users} />
      </dl>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={tr("Accounts by role")}>
          <dl className="divide-y divide-line">
            {Object.entries(ROLE_LABELS).map(([role, label]) => (
              <div key={role} className="flex justify-between py-2 text-sm">
                <dt className="text-muted">{tr(label)}</dt>
                <dd className="font-medium tabular-nums text-navy">
                  {m.role_counts[role as keyof typeof m.role_counts] ?? 0}
                </dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card title={tr("Security review")}>
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-muted">{tr("Audit events recorded")}</span>
              <span className="font-medium tabular-nums text-navy">{m.audit_total}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-muted">
                <ShieldAlert className="size-4 text-warn" aria-hidden />
                {tr("Denied or failed events")}
              </span>
              <span className="font-medium tabular-nums text-navy">
                {m.security_alerts}
              </span>
            </div>
            <a
              href="/admin/super/audit-logs"
              className="inline-block pt-1 text-sm text-brand underline"
            >
              {tr("Open the audit log")} →
            </a>
          </div>
        </Card>
      </div>
    </>
  );
}
