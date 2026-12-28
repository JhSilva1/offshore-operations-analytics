import { NavLink } from "react-router";

export function HseTabs() {
  const tab = ({ isActive }: { isActive: boolean }) =>
    `border-b-2 px-1 pb-2 text-sm transition-colors ${
      isActive ? "border-accent text-ink" : "border-transparent text-ink-muted hover:text-ink"
    }`;
  return (
    <nav aria-label="HSE" className="flex gap-6 border-b border-ocean-800">
      <NavLink to="/hse" end className={tab}>
        Rates
      </NavLink>
      <NavLink to="/hse/events" className={tab}>
        Events
      </NavLink>
    </nav>
  );
}
