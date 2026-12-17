import { Suspense, lazy } from "react";
import { Route, Routes } from "react-router";

import { LoadingState } from "../components/ui/states.tsx";

import { LoginPage } from "../features/auth/LoginPage.tsx";
import { RequireAuth, RequirePermission } from "../features/auth/RequireAuth.tsx";
import { NotFoundPage } from "../pages/NotFoundPage.tsx";
import { PlannedPage } from "../pages/PlannedPage.tsx";
import { SystemPage } from "../pages/SystemPage.tsx";
import { AppLayout } from "./AppLayout.tsx";

// The dashboard brings the chart library; it is downloaded only when the page is opened.
const DashboardPage = lazy(() =>
  import("../features/dashboard/DashboardPage.tsx").then((module) => ({
    default: module.DashboardPage,
  })),
);

// Module pages arrive in steps 4.10 and 4.11 of the MVP plan (PROJECT_STATUS.md).
const MODULES = [
  {
    path: "fleet",
    permission: "vessels:read",
    title: "Fleet",
    description: "Vessels, their status, equipment and current mission.",
    step: "4.10",
    endpoints: ["GET /api/v1/vessels", "GET /api/v1/vessels/{code}"],
  },
  {
    path: "equipment",
    permission: "equipment:read",
    title: "Equipment",
    description: "Equipment health, latest readings and open maintenance orders.",
    step: "4.10",
    endpoints: ["GET /api/v1/equipment", "GET /api/v1/equipment/{code}/readings"],
  },
  {
    path: "maintenance",
    permission: "maintenance:read",
    title: "Maintenance",
    description: "Maintenance orders, their workflow, and reliability (MTBF, MTTR).",
    step: "4.11",
    endpoints: ["GET /api/v1/maintenance/orders", "GET /api/v1/maintenance/reliability"],
  },
  {
    path: "fuel",
    permission: "fuel:read",
    title: "Fuel",
    description: "Fuel consumption by day, month and operating mode, and estimated CO2.",
    step: "4.11",
    endpoints: ["GET /api/v1/fuel/summary", "GET /api/v1/fuel/monthly"],
  },
  {
    path: "costs",
    permission: "costs:read",
    title: "Costs",
    description: "Operating cost by category, vessel and cost center, against budget.",
    step: "4.11",
    endpoints: ["GET /api/v1/costs/summary", "GET /api/v1/costs/monthly"],
  },
];

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route
          index
          element={
            <RequirePermission permission="dashboard:read">
              <Suspense fallback={<LoadingState label="Loading the dashboard" />}>
                <DashboardPage />
              </Suspense>
            </RequirePermission>
          }
        />
        {MODULES.map(({ path, permission, ...page }) => (
          <Route
            key={path}
            path={path}
            element={
              <RequirePermission permission={permission}>
                <PlannedPage {...page} />
              </RequirePermission>
            }
          />
        ))}
        <Route path="system" element={<SystemPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
