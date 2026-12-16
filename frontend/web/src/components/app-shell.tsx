"use client";

import { useEffect, useRef, useState } from "react";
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
import { LANGUAGE_COOKIE, translate, type Locale } from "@/lib/i18n";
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

function NavLinks({ nav, locale, onNavigate }: { nav: NavGroup[]; locale: Locale; onNavigate?: () => void }) {
  return (
    <nav aria-label={translate(locale, "Primary")}>
      {nav.map((group) => (
        <div key={group.group} className="mb-5">
          <p className="px-3 pb-2 text-[11px] font-semibold tracking-[0.08em] text-white/55 uppercase">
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
                    className={`flex min-h-11 items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${
                      item.active
                        ? "bg-brand font-medium text-white"
                        : "text-white/80 hover:bg-white/10 hover:text-white"
                    }`}
                  >
                    <Icon className="size-[18px] shrink-0" aria-hidden />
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
function SignOut({ locale }: { locale: Locale }) {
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
        className="flex min-h-11 w-full items-center gap-2 rounded-lg border border-white/15 px-3 py-2 text-sm text-white/80 hover:bg-white/10 hover:text-white disabled:opacity-60"
      >
        <LogOut className="size-4" aria-hidden />
        {translate(locale, "Sign out")}
      </button>
    </form>
  );
}

export function AppShell({
  user,
  locale,
  children,
}: {
  user: SessionUser;
  locale: Locale;
  children: React.ReactNode;
}) {
  const navigationDialog = useRef<HTMLDialogElement>(null);
  const [navigationOpen, setNavigationOpen] = useState(false);
  const closeNavigation = () => navigationDialog.current?.close();
  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 64rem)");
    const closeOnDesktop = () => {
      if (desktop.matches) navigationDialog.current?.close();
    };
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);
  // Highlighting follows the live URL, so it stays correct on client navigation.
  const nav = navigationFor(user.role, usePathname(), locale);
  const tr = (english: string) => translate(locale, english);

  const identity = (
    <div className="border-t border-white/10 p-3">
      <p className="px-3 pb-3 text-xs text-white/60">
        {tr("Signed in as")} <span className="font-semibold text-white">{user.user_code}</span>
      </p>
      <div className="space-y-2 px-0">
        <label className="block px-3 text-xs text-white/70">
          <span className="sr-only">Language / ភាសា</span>
          <select
            aria-label="Language / ភាសា"
            value={locale}
            onChange={(event) => {
              document.cookie = `${LANGUAGE_COOKIE}=${event.target.value}; Path=/; Max-Age=31536000; SameSite=Lax`;
              window.location.reload();
            }}
            className="min-h-11 w-full rounded-lg border border-white/20 bg-navy px-3 py-2 text-sm text-white"
          >
            <option value="en">English</option>
            <option value="km">ខ្មែរ</option>
          </select>
        </label>
        <a
          href="/change-password"
          className="flex min-h-11 items-center gap-2 rounded-lg border border-white/15 px-3 py-2 text-sm text-white/80 hover:bg-white/10 hover:text-white"
        >
          <KeyRound className="size-4" aria-hidden />
          {tr("Change password")}
        </a>
        <SignOut locale={locale} />
      </div>
    </div>
  );

  const brand = (
    <div className="flex items-center gap-3 border-b border-white/10 px-4 py-4">
      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-brand text-xs font-bold text-white">
        SMS
      </span>
      <span className="leading-tight">
        <span className="block text-sm font-semibold text-white">
          {tr("School Management")}
        </span>
        <span lang={locale === "km" ? "en" : "km"} className="block text-xs text-white/60">
          {locale === "km" ? "School Management" : "ប្រព័ន្ធគ្រប់គ្រងសាលារៀន"}
        </span>
      </span>
    </div>
  );

  return (
    <div className="min-h-dvh lg:flex">
      <a
        href="#main-content"
        className="sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:not-sr-only focus:rounded-lg focus:bg-white focus:px-4 focus:py-3 focus:text-navy"
      >
        {tr("Skip to content")}
      </a>

      <aside className="hidden w-64 shrink-0 flex-col justify-between bg-navy lg:sticky lg:top-0 lg:flex lg:h-dvh lg:overflow-y-auto">
        <div>
          {brand}
          <div className="px-2 py-5">
            <p className="px-3 pb-5">
              <span className="block text-sm font-semibold text-white">
                {locale === "km" ? user.role_label_kh : user.role_label_en}
              </span>
              <span lang={locale === "km" ? "en" : "km"} className="block text-xs text-white/60">
                {locale === "km" ? user.role_label_en : user.role_label_kh}
              </span>
            </p>
            <NavLinks nav={nav} locale={locale} />
          </div>
        </div>
        {identity}
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex min-h-16 items-center justify-between gap-3 border-b border-line bg-white px-4 py-2 lg:static lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => {
                navigationDialog.current?.showModal();
                setNavigationOpen(true);
              }}
              aria-label={tr("Open navigation")}
              aria-haspopup="dialog"
              aria-controls="mobile-navigation"
              aria-expanded={navigationOpen}
              className="grid size-11 shrink-0 place-items-center rounded-lg border border-line text-navy hover:bg-shell lg:hidden"
            >
              <Menu className="size-5" aria-hidden />
            </button>
            <div className="min-w-0">
              <p className="text-[11px] font-bold tracking-[0.08em] text-muted uppercase">
                {tr("School Management")}
              </p>
              <p className="truncate text-sm font-semibold text-navy">
                {locale === "km" ? user.role_label_kh : user.role_label_en}
              </p>
            </div>
          </div>
          <span className="rounded-lg border border-line bg-shell px-3 py-1.5 text-xs font-semibold text-navy">
            {user.user_code}
          </span>
        </header>

        <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-[82rem] scroll-mt-16 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>

      <dialog
        ref={navigationDialog}
        id="mobile-navigation"
        aria-label={tr("Mobile navigation")}
        onClose={() => setNavigationOpen(false)}
        onClick={(event) => {
          if (event.target === event.currentTarget) closeNavigation();
        }}
        className="fixed inset-0 m-0 h-dvh max-h-none w-full max-w-none bg-transparent p-0 backdrop:bg-navy/60 lg:hidden"
      >
        <div className="flex h-full w-80 max-w-[88vw] flex-col justify-between overflow-y-auto bg-navy shadow-xl">
          <div>
            <div className="flex items-center justify-between border-b border-white/10 pr-2">
              <div className="flex-1">{brand}</div>
              <button
                type="button"
                onClick={closeNavigation}
                aria-label={tr("Close navigation")}
                autoFocus
                className="grid size-11 place-items-center rounded-lg text-white/80 hover:bg-white/10"
              >
                <X className="size-5" aria-hidden />
              </button>
            </div>
            <div className="px-2 py-5">
              <NavLinks nav={nav} locale={locale} onNavigate={closeNavigation} />
            </div>
          </div>
          {identity}
        </div>
      </dialog>
    </div>
  );
}
