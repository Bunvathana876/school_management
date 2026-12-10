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
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 lang={locale} className="text-xl font-semibold text-navy">{title}</h1>
        {locale === "en" && titleKh && titleKh !== title ? (
          <p lang="km" className="text-sm text-muted">
            {titleKh}
          </p>
        ) : null}
        {description ? (
          <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>
        ) : null}
      </div>
      {children ? <div className="flex gap-2">{children}</div> : null}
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
    <section className="rounded-lg border border-line bg-white">
      {title ? (
        <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-navy">
          {title}
        </h2>
      ) : null}
      <div className="p-4">{children}</div>
      {footer ? (
        <div className="border-t border-line px-4 py-3 text-sm text-muted">
          {footer}
        </div>
      ) : null}
    </section>
  );
}

/** A compact figure. Shows real backend counts only; never a fake trend. */
export function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-lg border border-line bg-white px-4 py-3">
      <dt className="text-xs font-medium tracking-wide text-muted uppercase">
        {label}
      </dt>
      <dd className="mt-1 text-2xl font-semibold tabular-nums text-navy">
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
      className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${TONE[tone]}`}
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
    <p className="rounded-lg border border-dashed border-line bg-white px-4 py-8 text-center text-sm text-muted">
      {message}
    </p>
  );
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="rounded-lg border border-bad/30 bg-bad/5 px-4 py-3 text-sm text-bad"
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
      className="inline-flex items-center gap-2 rounded-md bg-brand px-3 py-2 text-sm font-medium text-white hover:bg-brand/90 focus-visible:outline-2"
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
      className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-navy hover:bg-shell"
    >
      {children}
    </a>
  );
}
