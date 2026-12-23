import { NavLink } from "react-router";

/** List | Timeline | Performance, under the page title of the mission pages. */
export function MissionsTabs() {
  const tab = ({ isActive }: { isActive: boolean }) =>
    `border-b-2 px-1 pb-2 text-sm transition-colors ${
      isActive ? "border-accent text-ink" : "border-transparent text-ink-muted hover:text-ink"
    }`;
  return (
    <nav aria-label="Missions" className="flex gap-6 border-b border-ocean-800">
      <NavLink to="/missions" end className={tab}>
        List
      </NavLink>
      <NavLink to="/missions/timeline" className={tab}>
        Timeline
      </NavLink>
      <NavLink to="/missions/performance" className={tab}>
        Performance
      </NavLink>
    </nav>
  );
}
