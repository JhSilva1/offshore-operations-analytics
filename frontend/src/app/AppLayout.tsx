import { LogOut, Menu, Waves, X } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { AlertsBadge } from "../features/alerts/AlertsBadge.tsx";
import { hasPermission, useLogout, useSession } from "../features/auth/session.ts";
import { NAV_ITEMS } from "./navigation.ts";

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <span className="grid size-9 place-items-center rounded-lg bg-ocean-800 text-accent">
        <Waves aria-hidden="true" className="size-5" />
      </span>
      <div className="leading-tight">
        <p className="text-sm font-semibold tracking-wide text-ink">OOAD</p>
        <p className="text-xs text-ink-muted">Offshore Operations Analytics</p>
      </div>
    </div>
  );
}

function NavList() {
  const { data: user } = useSession();
  const items = NAV_ITEMS.filter(
    (item) => item.permission === null || hasPermission(user, item.permission),
  );
  return (
    <ul className="space-y-1">
      {items.map(({ to, label, icon: Icon, badge }) => (
        <li key={to}>
          <NavLink
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
                isActive
                  ? "bg-ocean-800 font-medium text-ink"
                  : "text-ink-muted hover:bg-navy-900 hover:text-ink"
              }`
            }
          >
            <Icon aria-hidden="true" className="size-4" />
            {label}
            {badge === "alerts" && <AlertsBadge />}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

/** The signed-in frame: sidebar (a menu on small screens), top bar with the user, page area. */
export function AppLayout() {
  const { data: user } = useSession();
  const logout = useLogout();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  // Close the small-screen menu after moving to another page, or with the Escape key.
  useEffect(() => setMenuOpen(false), [location.pathname]);
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  function signOut() {
    logout.mutate(undefined, { onSettled: () => void navigate("/login", { replace: true }) });
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[16rem_1fr]">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-accent focus:px-3 focus:py-2 focus:text-navy-950"
      >
        Skip to content
      </a>

      <aside className="hidden border-r border-ocean-800 lg:flex lg:flex-col">
        <div className="px-5 py-5">
          <Brand />
        </div>
        <nav aria-label="Main" className="flex-1 px-3">
          <NavList />
        </nav>
        <p className="px-5 py-4 text-xs text-ink-muted">All data is simulated.</p>
      </aside>

      <div className="flex min-w-0 flex-col">
        <header className="border-b border-ocean-800">
          <div className="flex items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3 lg:hidden">
              <button
                type="button"
                aria-expanded={menuOpen}
                aria-controls="mobile-nav"
                aria-label={menuOpen ? "Close menu" : "Open menu"}
                onClick={() => setMenuOpen((open) => !open)}
                className="grid size-9 place-items-center rounded-md border border-ocean-800 text-ink-muted hover:text-ink"
              >
                {menuOpen ? (
                  <X aria-hidden="true" className="size-4" />
                ) : (
                  <Menu aria-hidden="true" className="size-4" />
                )}
              </button>
              <Brand />
            </div>
            <span className="hidden shrink-0 whitespace-nowrap rounded-full border border-warn/40 bg-warn/10 px-3 py-1 text-xs font-medium text-warn sm:inline lg:order-first">
              Simulated data
            </span>
            <div className="flex min-w-0 items-center gap-3">
              <div className="hidden min-w-0 text-right leading-tight sm:block">
                <p className="truncate text-sm text-ink">{user?.full_name}</p>
                <p className="truncate text-xs text-ink-muted">{user?.role}</p>
              </div>
              <button
                type="button"
                onClick={signOut}
                disabled={logout.isPending}
                className="flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md border border-ocean-800 px-3 py-1.5 text-sm text-ink-muted transition-colors hover:border-accent hover:text-accent disabled:opacity-60"
              >
                <LogOut aria-hidden="true" className="size-4" />
                Sign out
              </button>
            </div>
          </div>
          {menuOpen && (
            <nav
              id="mobile-nav"
              aria-label="Main"
              className="border-t border-ocean-800 px-3 py-3 lg:hidden"
            >
              <NavList />
            </nav>
          )}
        </header>

        <main id="content" tabIndex={-1} className="flex-1 px-4 py-8 sm:px-6 lg:px-10">
          <div className="mx-auto max-w-6xl">
            <Outlet />
          </div>
        </main>

        <footer className="border-t border-ocean-800">
          <p className="px-4 py-4 text-xs text-ink-muted sm:px-6 lg:px-10">
            Independent portfolio project. All data is fictitious and has no link to any real
            company.
          </p>
        </footer>
      </div>
    </div>
  );
}
