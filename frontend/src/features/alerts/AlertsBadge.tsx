import { hasPermission, useSession } from "../auth/session.ts";
import { useAlertSummary } from "./api.ts";

/** Count of alerts nobody has acknowledged yet, next to "Alerts" in the menu. */
export function AlertsBadge() {
  const { data: user } = useSession();
  const summary = useAlertSummary(hasPermission(user, "alerts:read"));
  const count = summary.data?.open ?? 0;
  if (count === 0) return null;
  return (
    <span className="ml-auto rounded-full bg-warn/15 px-2 py-0.5 font-mono text-xs text-warn">
      {count > 99 ? "99+" : count}
      <span className="sr-only"> waiting</span>
    </span>
  );
}
