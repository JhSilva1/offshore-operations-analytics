import { Construction } from "lucide-react";

import { PageHeader } from "../components/ui/PageHeader.tsx";

/**
 * A page whose content is built in a later step of the MVP plan. It says so plainly instead
 * of showing made-up numbers; the API behind it already works (Swagger, /docs on the API).
 */
export function PlannedPage({
  title,
  description,
  step,
  endpoints,
}: {
  title: string;
  description: string;
  step: string;
  endpoints: string[];
}) {
  return (
    <div className="space-y-6">
      <PageHeader title={title} description={description} />
      <section
        aria-labelledby="planned-title"
        className="rounded-lg border border-dashed border-ocean-800 px-6 py-8"
      >
        <div className="flex items-start gap-3">
          <Construction aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-warn" />
          <div>
            <h2 id="planned-title" className="text-sm font-semibold text-ink">
              This page is built in step {step}
            </h2>
            <p className="mt-1 text-sm text-ink-muted">
              The API it will use is ready and can be tried in Swagger (
              <code className="font-mono text-ink">/docs</code> on the API, port 8000 in Docker):
            </p>
            <ul className="mt-3 space-y-1">
              {endpoints.map((endpoint) => (
                <li key={endpoint} className="font-mono text-xs text-ink-muted">
                  {endpoint}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
