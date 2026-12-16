import { Link } from "react-router";

import { EmptyState } from "../components/ui/states.tsx";

export function NotFoundPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-ink sm:text-2xl">Page not found</h1>
      <EmptyState
        title="There is no page at this address"
        action={
          <Link to="/" className="text-sm text-accent underline">
            Go to the dashboard
          </Link>
        }
      >
        Check the address, or use the menu.
      </EmptyState>
    </div>
  );
}
