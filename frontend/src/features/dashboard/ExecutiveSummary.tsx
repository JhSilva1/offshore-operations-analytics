import { FileText, Loader2 } from "lucide-react";

import { ErrorState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY } from "../../components/ui/styles.ts";
import { useSummary } from "../assistant/api.ts";

/**
 * On request, a few sentences about the KPIs of the period (phase 6, step 6.7). The model may
 * word them; its text is shown only if every number matches the KPIs, otherwise the API sends
 * fixed sentences built from the same values. Parent keys this by period and vessel.
 */
export function ExecutiveSummary({
  start,
  end,
  vessel,
}: {
  start: string;
  end: string;
  vessel: string | null;
}) {
  const summary = useSummary();
  const data = summary.data;

  return (
    <section
      aria-labelledby="summary-title"
      className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="summary-title" className="text-sm font-semibold text-ink">
          Summary of the period
        </h2>
        <button
          type="button"
          className={BUTTON_SECONDARY}
          disabled={summary.isPending}
          onClick={() => summary.mutate({ start, end, ...(vessel ? { vessel_code: vessel } : {}) })}
        >
          {summary.isPending ? (
            <Loader2 aria-hidden="true" className="size-4 animate-spin" />
          ) : (
            <FileText aria-hidden="true" className="size-4" />
          )}
          {data ? "Write again" : "Write a summary"}
        </button>
      </div>
      {!data && !summary.isPending && !summary.isError && (
        <p className="mt-2 text-sm text-ink-muted">
          A few sentences about the figures above. With a local model on a CPU this can take about a
          minute.
        </p>
      )}
      {summary.isPending && (
        <p role="status" aria-live="polite" className="mt-2 text-sm text-ink-muted">
          Writing the summary…
        </p>
      )}
      {summary.isError && (
        <div className="mt-3">
          <ErrorState error={summary.error} />
        </div>
      )}
      {data && !summary.isPending && (
        <div className="mt-2 space-y-2">
          <p className="text-sm text-ink">{data.summary}</p>
          <p className="text-xs text-ink-muted">
            {data.source === "model"
              ? `Worded by ${data.model}; every figure checked against the KPIs.`
              : `Built from the KPIs with fixed sentences (${data.reason}).`}{" "}
            Same values as the cards ·{" "}
            {data.seconds.toLocaleString("en-US", { maximumFractionDigits: 1 })} s
          </p>
        </div>
      )}
    </section>
  );
}
