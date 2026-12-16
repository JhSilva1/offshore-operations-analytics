import { Loader2, LogIn, Waves } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";

import { ApiError } from "../../lib/api.ts";
import { useLogin, useSession } from "./session.ts";

// Demo accounts created by `python -m app.cli create-demo-users` (one per role).
// Their password is DEMO_USERS_PASSWORD in .env; it is never written in the code.
export const DEMO_ACCOUNTS = [
  { role: "Administrator", email: "demo.admin@ooad.example" },
  { role: "Operations Manager", email: "demo.operations@ooad.example" },
  { role: "Maintenance Analyst", email: "demo.maintenance@ooad.example" },
  { role: "Data Analyst", email: "demo.analyst@ooad.example" },
  { role: "Viewer", email: "demo.viewer@ooad.example" },
];

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) {
      return "Wrong e-mail or password. After 5 wrong passwords the account is locked for 15 minutes.";
    }
    if (error.status === 429) {
      return "Too many sign-in attempts from this address. Wait one minute and try again.";
    }
    if (error.status === 0) {
      return "The API did not answer. Check that the backend container is running.";
    }
  }
  return "Sign-in failed. Try again in a moment.";
}

export function LoginPage() {
  const session = useSession();
  const login = useLogin();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const from = (location.state as { from?: string } | null)?.from ?? "/";
  if (session.data) return <Navigate to={from} replace />;

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    login.mutate(
      { email: email.trim(), password },
      { onSuccess: () => void navigate(from, { replace: true }) },
    );
  }

  const inputClass =
    "mt-1 block w-full rounded-md border border-ocean-800 bg-navy-950 px-3 py-2 text-sm text-ink placeholder:text-ink-muted/60 focus:border-accent";

  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-lg bg-ocean-800 text-accent">
            <Waves aria-hidden="true" className="size-5" />
          </span>
          <div className="leading-tight">
            <p className="text-sm font-semibold tracking-wide text-ink">OOAD</p>
            <p className="text-xs text-ink-muted">Offshore Operations Analytics</p>
          </div>
        </div>

        <h1 className="mt-8 text-xl font-semibold text-ink">Sign in</h1>
        <p className="mt-1 text-sm text-ink-muted">
          {location.state ? "Sign in to continue." : "Use one of the demo accounts below."}
        </p>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="email" className="text-sm text-ink-muted">
              E-mail
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="password" className="text-sm text-ink-muted">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className={inputClass}
            />
          </div>

          {login.isError && (
            <p role="alert" className="rounded-md bg-critical/10 px-3 py-2 text-sm text-critical">
              {loginErrorMessage(login.error)}
            </p>
          )}

          <button
            type="submit"
            disabled={login.isPending}
            className="flex w-full items-center justify-center gap-2 rounded-md bg-accent px-3 py-2 text-sm font-semibold text-navy-950 transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60"
          >
            {login.isPending ? (
              <Loader2 aria-hidden="true" className="size-4 animate-spin" />
            ) : (
              <LogIn aria-hidden="true" className="size-4" />
            )}
            Sign in
          </button>
        </form>

        <section aria-labelledby="demo-title" className="mt-8 border-t border-ocean-800 pt-6">
          <h2 id="demo-title" className="text-sm font-semibold text-ink">
            Demo accounts
          </h2>
          <p className="mt-1 text-xs text-ink-muted">
            One account per role. The password is <code>DEMO_USERS_PASSWORD</code> from your{" "}
            <code>.env</code>. Choose one to fill in the e-mail.
          </p>
          <ul className="mt-3 space-y-1">
            {DEMO_ACCOUNTS.map((account) => (
              <li key={account.email}>
                <button
                  type="button"
                  onClick={() => setEmail(account.email)}
                  className="flex w-full items-center justify-between gap-3 rounded-md px-2 py-1.5 text-left text-sm text-ink-muted hover:bg-navy-900 hover:text-ink"
                >
                  <span>{account.role}</span>
                  <span className="truncate font-mono text-xs">{account.email}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>

        <p className="mt-8 text-xs text-ink-muted">
          Independent portfolio project. All data is simulated and has no link to any real company.
        </p>
      </div>
    </main>
  );
}
