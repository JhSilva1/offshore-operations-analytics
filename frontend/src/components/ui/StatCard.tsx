/** One headline number with its unit and a line of context (what it is made of, which way is good). */
export function StatCard({
  label,
  value,
  unit,
  note,
}: {
  label: string;
  value: string;
  unit?: string;
  note?: string;
}) {
  return (
    <div className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
      <p className="text-sm text-ink-muted">{label}</p>
      <p className="mt-1 font-mono text-2xl font-semibold text-ink">
        {value}
        {unit && value !== "—" && (
          <span className="ml-1 text-sm font-normal text-ink-muted">{unit}</span>
        )}
      </p>
      {note && <p className="mt-1 text-xs text-ink-muted">{note}</p>}
    </div>
  );
}
