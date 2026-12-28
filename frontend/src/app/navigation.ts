import {
  Activity,
  Banknote,
  Bell,
  Cog,
  Fuel,
  HardHat,
  LayoutDashboard,
  MessageSquareText,
  Route,
  ScrollText,
  Ship,
  Wrench,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type NavItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Permission the API asks for; null: every signed-in user. */
  permission: string | null;
  /** Shows the count of alerts waiting next to the label. */
  badge?: "alerts";
};

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, permission: "dashboard:read" },
  { to: "/fleet", label: "Fleet", icon: Ship, permission: "vessels:read" },
  { to: "/missions", label: "Missions", icon: Route, permission: "missions:read" },
  {
    to: "/alerts",
    label: "Alerts",
    icon: Bell,
    permission: "alerts:read",
    badge: "alerts",
  },
  { to: "/hse", label: "HSE", icon: HardHat, permission: "hse:read" },
  { to: "/equipment", label: "Equipment", icon: Cog, permission: "equipment:read" },
  { to: "/maintenance", label: "Maintenance", icon: Wrench, permission: "maintenance:read" },
  { to: "/fuel", label: "Fuel", icon: Fuel, permission: "fuel:read" },
  { to: "/costs", label: "Costs", icon: Banknote, permission: "costs:read" },
  // Every signed-in user; each tool checks the permission of its page (ADR-0012).
  { to: "/assistant", label: "Assistant", icon: MessageSquareText, permission: null },
  { to: "/audit", label: "Audit log", icon: ScrollText, permission: "audit:read" },
  { to: "/system", label: "System status", icon: Activity, permission: null },
];
