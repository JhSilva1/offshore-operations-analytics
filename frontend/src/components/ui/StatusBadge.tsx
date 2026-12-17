export type Tone = "ok" | "warn" | "critical" | "neutral" | "muted";

const DOT: Record<Tone, string> = {
  ok: "bg-ok",
  warn: "bg-warn",
  critical: "bg-critical",
  neutral: "bg-accent",
  muted: "bg-ink-muted",
};

/** A state as text with a colored dot: the color helps, the word carries the meaning. */
export function StatusBadge({ label, tone }: { label: string; tone: Tone }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-sm text-ink">
      <span aria-hidden="true" className={`size-2 rounded-full ${DOT[tone]}`} />
      {label}
    </span>
  );
}
