import {
  Activity,
  Banknote,
  Cog,
  Fuel,
  LayoutDashboard,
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
};

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, permission: "dashboard:read" },
  { to: "/fleet", label: "Fleet", icon: Ship, permission: "vessels:read" },
  { to: "/equipment", label: "Equipment", icon: Cog, permission: "equipment:read" },
  { to: "/maintenance", label: "Maintenance", icon: Wrench, permission: "maintenance:read" },
  { to: "/fuel", label: "Fuel", icon: Fuel, permission: "fuel:read" },
  { to: "/costs", label: "Costs", icon: Banknote, permission: "costs:read" },
  { to: "/system", label: "System status", icon: Activity, permission: null },
];
