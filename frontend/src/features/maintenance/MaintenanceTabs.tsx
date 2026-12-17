import { NavLink } from "react-router";

/** Orders | Reliability, under the page title of the maintenance pages. */
export function MaintenanceTabs() {
  const tab = ({ isActive }: { isActive: boolean }) =>
    `border-b-2 px-1 pb-2 text-sm transition-colors ${
      isActive ? "border-accent text-ink" : "border-transparent text-ink-muted hover:text-ink"
    }`;
  return (
    <nav aria-label="Maintenance" className="flex gap-6 border-b border-ocean-800">
      <NavLink to="/maintenance" end className={tab}>
        Orders
      </NavLink>
      <NavLink to="/maintenance/reliability" className={tab}>
        Reliability
      </NavLink>
    </nav>
  );
}
