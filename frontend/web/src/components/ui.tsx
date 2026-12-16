import type { ReactNode } from "react";
import type { Locale } from "@/lib/i18n";

/** Page header: title, optional Khmer subtitle, optional actions. */
export function PageHeader({
  title,
  titleKh,
  description,
  locale = "en",
  children,
}: {
  title: string;
  titleKh?: string;
  description?: string;
  locale?: Locale;
  children?: ReactNode;
}) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
      <div className="min-w-0">
        <h1 lang={locale} className="text-2xl font-semibold tracking-tight text-navy sm:text-[28px]">{title}</h1>
        {locale === "en" && titleKh && titleKh !== title ? (
          <p lang="km" className="mt-0.5 text-sm text-muted">
            {titleKh}
          </p>
        ) : null}
        {description ? (
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">{description}</p>
        ) : null}
      </div>
      {children ? <div className="flex flex-wrap gap-2">{children}</div> : null}
    </header>
  );
}

export function Card({
  title,
  children,
  footer,
}: {
  title?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-line bg-white shadow-sm">
      {title ? (
        <h2 className="border-b border-line px-5 py-3.5 text-sm font-semibold text-navy">
          {title}
        </h2>
      ) : null}
      <div className="p-5">{children}</div>
      {footer ? (
        <div className="border-t border-line px-5 py-3 text-sm text-muted">
          {footer}
        </div>
      ) : null}
    </section>
  );
}

/** A compact figure. Shows real backend counts only; never a fake trend. */
export function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-xl border border-line bg-white px-5 py-4 shadow-sm">
      <dt className="text-xs font-semibold tracking-wide text-muted uppercase">
        {label}
      </dt>
      <dd className="mt-2 text-[28px] leading-none font-semibold tabular-nums tracking-tight text-navy">
        {value}
      </dd>
    </div>
  );
}

const TONE = {
  ok: "bg-ok/10 text-ok",
  warn: "bg-warn/10 text-warn",
  bad: "bg-bad/10 text-bad",
  neutral: "bg-shell text-muted",
} as const;

export type Tone = keyof typeof TONE;

/** Status pill. Color carries meaning, so the label always repeats it. */
export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center rounded-md px-2.5 py-1 text-xs font-medium ${TONE[tone]}`}
    >
      {children}
    </span>
  );
}

/** Maps backend workflow states to a tone. Unknown states stay neutral. */
export function statusTone(status: string): Tone {
  if (["approved", "published", "active", "submitted", "locked"].includes(status))
    return "ok";
  if (["draft", "pending", "returned", "not opened", "setup"].includes(status))
    return "warn";
  if (["cancelled", "revoked", "archived", "retired"].includes(status))
    return "bad";
  return "neutral";
}

export function Empty({ message }: { message: string }) {
  return (
    <p className="rounded-xl border border-dashed border-line bg-white px-5 py-10 text-center text-sm text-muted">
      {message}
    </p>
  );
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="rounded-xl border border-bad/30 bg-bad/5 px-5 py-4 text-sm text-bad"
    >
      {message}
    </p>
  );
}

/** Link to a Flask-rendered form. These keep CSRF and step-up intact. */
export function ActionLink({
  href,
  children,
}: {
  href: string;
  children: ReactNode;
}) {
  return (
    <a
      href={href}
      className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-brand/90"
    >
      {children}
    </a>
  );
}

export function QuietLink({
  href,
  children,
}: {
  href: string;
  children: ReactNode;
}) {
  return (
    <a
      href={href}
      className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-line bg-white px-4 py-2 text-sm font-semibold text-navy transition-colors hover:bg-shell"
    >
      {children}
    </a>
  );
}
