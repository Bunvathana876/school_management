import type { Metadata } from "next";
import { ShieldAlert } from "lucide-react";
import { apiGet } from "@/lib/api";
import { Card, PageHeader, Stat, ActionLink } from "@/components/ui";
import type { SuperMetrics } from "@/lib/types";

export const metadata: Metadata = { title: "Super Admin" };

const ROLE_LABELS: Record<string, string> = {
  super_admin: "Super admins",
  academic_admin: "Academic admins",
  teacher: "Teachers",
  student: "Students",
  parent: "Parents",
};

export default async function SuperDashboard() {
  const m = await apiGet<SuperMetrics>("/admin/super/metrics");
  return (
    <>
      <PageHeader
        title="Security & accounts"
        titleKh="សុវត្ថិភាព និងគណនី"
        description="Account lifecycle and security review. Academic settings stay with the academic admin."
      >
        <ActionLink href="/admin/super/users/new">Create account</ActionLink>
      </PageHeader>

      <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Total users" value={m.total_users} />
        <Stat label="Active" value={m.active_users} />
        <Stat label="MFA enabled" value={m.mfa_users} />
        <Stat label="Must reset password" value={m.pending_password_users} />
      </dl>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Accounts by role">
          <dl className="divide-y divide-line">
            {Object.entries(ROLE_LABELS).map(([role, label]) => (
              <div key={role} className="flex justify-between py-2 text-sm">
                <dt className="text-muted">{label}</dt>
                <dd className="font-medium tabular-nums text-navy">
                  {m.role_counts[role as keyof typeof m.role_counts] ?? 0}
                </dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card title="Security review">
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-muted">Audit events recorded</span>
              <span className="font-medium tabular-nums text-navy">{m.audit_total}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-muted">
                <ShieldAlert className="size-4 text-warn" aria-hidden />
                Denied or failed events
              </span>
              <span className="font-medium tabular-nums text-navy">
                {m.security_alerts}
              </span>
            </div>
            <a
              href="/admin/super/audit-logs"
              className="inline-block pt-1 text-sm text-brand underline"
            >
              Open the audit log →
            </a>
          </div>
        </Card>
      </div>
    </>
  );
}
