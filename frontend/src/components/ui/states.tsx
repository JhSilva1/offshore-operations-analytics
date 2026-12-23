// Shared loading, empty and error states, so every page shows the same messages.

import { AlertTriangle, Inbox, Loader2, Lock, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

import { ApiError } from "../../lib/api.ts";

export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-6 text-sm text-ink-muted"
    >
      <Loader2 aria-hidden="true" className="size-4 animate-spin text-accent" />
      {label}…
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div
      role="status"
      className="rounded-lg border border-dashed border-ocean-800 px-6 py-10 text-center"
    >
      <Inbox aria-hidden="true" className="mx-auto size-8 text-ink-muted" />
      <h2 className="mt-3 text-sm font-semibold text-ink">{title}</h2>
      {children && <div className="mx-auto mt-1 max-w-md text-sm text-ink-muted">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export type ErrorDescription = { title: string; message: string; canRetry: boolean };

/** Plain-language text for an error thrown by apiRequest (or anything else). */
export function describeError(error: unknown): ErrorDescription {
  if (!(error instanceof ApiError)) {
    return { title: "Something went wrong", message: "Reload the page.", canRetry: true };
  }
  if (error.status === 0) {
    return {
      title: "The API did not answer",
      message: "Check that the backend container is running: docker compose ps",
      canRetry: true,
    };
  }
  if (error.status === 401) {
    return { title: "Session expired", message: "Sign in again to continue.", canRetry: false };
  }
  if (error.status === 403) {
    return {
      title: "No access",
      message: "Your role does not have permission for this information.",
      canRetry: false,
    };
  }
  if (error.status === 404) {
    return { title: "Not found", message: error.message, canRetry: false };
  }
  if (error.status === 409) {
    return { title: "Already used", message: error.message, canRetry: false };
  }
  if (error.status === 422) {
    return { title: "Invalid request", message: error.message, canRetry: false };
  }
  if (error.status === 504) {
    return {
      title: "No answer in time",
      message: "The server took too long to answer. Try again in a moment.",
      canRetry: true,
    };
  }
  if (error.status === 429) {
    return { title: "Too many requests", message: "Wait a minute and try again.", canRetry: true };
  }
  return {
    title: "Server error",
    message: `The API answered HTTP ${error.status}. Try again in a moment.`,
    canRetry: true,
  };
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { title, message, canRetry } = describeError(error);
  return (
    <div role="alert" className="rounded-lg border border-critical/40 bg-critical/10 px-4 py-4">
      <div className="flex items-start gap-3">
        <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-critical" />
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          <p className="mt-1 text-sm text-ink-muted">{message}</p>
        </div>
        {onRetry && canRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="flex shrink-0 items-center gap-2 rounded-md border border-ocean-800 px-3 py-1.5 text-sm text-ink-muted transition-colors hover:border-accent hover:text-accent"
          >
            <RefreshCw aria-hidden="true" className="size-4" />
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

export function ForbiddenState({ permission }: { permission: string }) {
  return (
    <div className="rounded-lg border border-ocean-800 bg-navy-900 px-6 py-10 text-center">
      <Lock aria-hidden="true" className="mx-auto size-8 text-warn" />
      {/* Replaces the whole page, so it carries the page's h1. */}
      <h1 className="mt-3 text-base font-semibold text-ink">No access</h1>
      <p className="mx-auto mt-1 max-w-md text-sm text-ink-muted">
        Your role does not include the permission{" "}
        <code className="font-mono text-ink">{permission}</code>. Ask an administrator if you need
        it.
      </p>
    </div>
  );
}
