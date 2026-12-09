"use client";

import { useState } from "react";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  CalendarDays,
  ClipboardCheck,
  FileText,
  GraduationCap,
  Grid,
  KeyRound,
  Link2,
  LogOut,
  Menu,
  School,
  ScrollText,
  Settings,
  ShieldCheck,
  Table,
  UserPlus,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { navigationFor } from "@/lib/navigation";
import type { NavGroup } from "@/lib/types";
import type { SessionUser } from "@/lib/types";

/** Backend icon names map to a fixed set; anything unknown falls back. */
const ICONS: Record<string, LucideIcon> = {
  grid: Grid,
  users: Users,
  "user-plus": UserPlus,
  "shield-check": ShieldCheck,
  settings: Settings,
  school: School,
  "book-open": BookOpen,
  "calendar-days": CalendarDays,
  "clipboard-check": ClipboardCheck,
  "file-text": FileText,
  "graduation-cap": GraduationCap,
  link: Link2,
  "scroll-text": ScrollText,
  table: Table,
  key: KeyRound,
};

function NavLinks({ nav, onNavigate }: { nav: NavGroup[]; onNavigate?: () => void }) {
  return (
    <nav aria-label="Primary">
      {nav.map((group) => (
        <div key={group.group} className="mb-5">
          <p className="px-3 pb-1.5 text-xs font-semibold tracking-wide text-white/50 uppercase">
            {group.group}
          </p>
          <ul>
            {group.items.map((item) => {
              const Icon = ICONS[item.icon] ?? Grid;
              return (
                <li key={item.href}>
                  <a
                    href={item.href}
                    onClick={onNavigate}
                    aria-current={item.active ? "page" : undefined}
                    className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-sm ${
                      item.active
                        ? "bg-brand text-white"
                        : "text-white/80 hover:bg-white/10"
                    }`}
                  >
                    <Icon className="size-4 shrink-0" aria-hidden />
                    <span>{item.label}</span>
                  </a>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/**
 * Sign out posts the original Flask logout form. The CSRF token is fetched by
 * the browser at click time so it matches this browser's own session cookie.
 */
function SignOut() {
  const [busy, setBusy] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    try {
      const response = await fetch("/api/csrf", { cache: "no-store" });
      if (!response.ok) throw new Error(String(response.status));
      const { csrf_token } = (await response.json()) as { csrf_token: string };
      (form.elements.namedItem("csrf_token") as HTMLInputElement).value = csrf_token;
      form.submit();
    } catch {
      // Session already gone: a full navigation to the Flask login page is
      // correct here (it is not a Next.js route).
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/login");
    }
  }
  return (
    <form method="post" action="/logout" onSubmit={submit}>
      <input type="hidden" name="csrf_token" defaultValue="" />
      <button
        type="submit"
        disabled={busy}
        className="flex w-full items-center gap-2 rounded-md border border-white/15 px-3 py-2 text-sm text-white/80 hover:bg-white/10"
      >
        <LogOut className="size-4" aria-hidden />
        Sign out
      </button>
    </form>
  );
}

export function AppShell({
  user,
  children,
}: {
  user: SessionUser;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  // Highlighting follows the live URL, so it stays correct on client navigation.
  const nav = navigationFor(user.role, usePathname());

  const identity = (
    <div className="border-t border-white/10 p-3">
      <p className="px-3 pb-2 text-xs text-white/50">
        Signed in as <span className="font-medium text-white/80">{user.user_code}</span>
      </p>
      <div className="space-y-2 px-0">
        <a
          href="/change-password"
          className="flex items-center gap-2 rounded-md border border-white/15 px-3 py-2 text-sm text-white/80 hover:bg-white/10"
        >
          <KeyRound className="size-4" aria-hidden />
          Change password
        </a>
        <SignOut />
      </div>
    </div>
  );

  const brand = (
    <div className="flex items-center gap-2.5 border-b border-white/10 px-4 py-4">
      <span className="grid size-8 shrink-0 place-items-center rounded bg-brand text-xs font-bold text-white">
        SMS
      </span>
      <span className="leading-tight">
        <span className="block text-sm font-semibold text-white">
          School Management
        </span>
        <span lang="km" className="block text-xs text-white/60">
          ប្រព័ន្ធគ្រប់គ្រងសាលារៀន
        </span>
      </span>
    </div>
  );

  return (
    <div className="flex min-h-dvh flex-col lg:flex-row">
      {/* Compact header: mobile menu button and role. */}
      <header className="flex items-center justify-between gap-3 border-b border-line bg-white px-4 py-3 lg:hidden">
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open navigation"
          className="rounded-md border border-line p-2 text-navy"
        >
          <Menu className="size-5" aria-hidden />
        </button>
        <span className="text-sm font-semibold text-navy">{user.role_label_en}</span>
      </header>

      <aside className="hidden w-64 shrink-0 flex-col justify-between bg-navy lg:flex">
        <div>
          {brand}
          <div className="px-2 py-4">
            <p className="px-3 pb-4">
              <span className="block text-sm font-semibold text-white">
                {user.role_label_en}
              </span>
              <span lang="km" className="block text-xs text-white/60">
                {user.role_label_kh}
              </span>
            </p>
            <NavLinks nav={nav} />
          </div>
        </div>
        {identity}
      </aside>

      {/* Mobile drawer */}
      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            onClick={() => setOpen(false)}
            className="absolute inset-0 bg-navy/50"
          />
          <div className="absolute inset-y-0 left-0 flex w-72 flex-col justify-between overflow-y-auto bg-navy">
            <div>
              <div className="flex items-center justify-between border-b border-white/10 pr-2">
                <div className="flex-1">{brand}</div>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close navigation"
                  className="rounded-md p-2 text-white/70"
                >
                  <X className="size-5" aria-hidden />
                </button>
              </div>
              <div className="px-2 py-4">
                <NavLinks nav={nav} onNavigate={() => setOpen(false)} />
              </div>
            </div>
            {identity}
          </div>
        </div>
      ) : null}

      <main className="min-w-0 flex-1 px-4 py-6 lg:px-8">{children}</main>
    </div>
  );
}
