import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { ErrorState, ForbiddenState, LoadingState } from "../../components/ui/states.tsx";
import { hasPermission, useSession } from "./session.ts";

/** Renders its children for a signed-in user; otherwise goes to /login and comes back after. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const session = useSession();
  const location = useLocation();

  if (session.isPending) {
    return (
      <div className="mx-auto max-w-md px-6 py-20">
        <LoadingState label="Checking your session" />
      </div>
    );
  }
  if (session.isError) {
    return (
      <div className="mx-auto max-w-md px-6 py-20">
        <ErrorState error={session.error} onRetry={() => void session.refetch()} />
      </div>
    );
  }
  if (!session.data) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return children;
}

/** Shows the page only to roles with `permission`; the API checks it again on every request. */
export function RequirePermission({
  permission,
  children,
}: {
  permission: string;
  children: ReactNode;
}) {
  const { data: user } = useSession();
  if (!hasPermission(user, permission)) return <ForbiddenState permission={permission} />;
  return children;
}
