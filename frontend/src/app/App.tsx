import { Waves } from "lucide-react";

import { SystemStatusCard } from "../features/system-status/SystemStatusCard.tsx";

export function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-ocean-800">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-lg bg-ocean-800 text-accent">
              <Waves aria-hidden="true" className="size-5" />
            </span>
            <div className="leading-tight">
              <p className="text-sm font-semibold tracking-wide text-ink">OOAD</p>
              <p className="text-xs text-ink-muted">Offshore Operations Analytics</p>
            </div>
          </div>
          <span className="shrink-0 whitespace-nowrap rounded-full border border-warn/40 bg-warn/10 px-3 py-1 text-xs font-medium text-warn">
            Simulated data
          </span>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10">
        <p className="font-mono text-xs uppercase tracking-widest text-accent">
          Phase 2 · Technical foundation
        </p>
        <h1 className="mt-2 text-2xl font-semibold text-ink sm:text-3xl">
          Offshore Operations Analytics Dashboard
        </h1>
        <p className="mt-3 max-w-2xl text-ink-muted">
          Fleet, equipment, maintenance, fuel and cost analytics for simulated offshore support
          operations. The dashboard modules arrive in phase 4.
        </p>

        <div className="mt-8 max-w-md">
          <SystemStatusCard />
        </div>
      </main>

      <footer className="border-t border-ocean-800">
        <p className="mx-auto max-w-5xl px-6 py-4 text-xs text-ink-muted">
          Independent portfolio project. All data is fictitious and has no link to any real
          company.
        </p>
      </footer>
    </div>
  );
}
