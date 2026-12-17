import { Suspense, lazy } from "react";
import type { ReactElement } from "react";
import { Route, Routes } from "react-router";

import { LoadingState } from "../components/ui/states.tsx";

import { LoginPage } from "../features/auth/LoginPage.tsx";
import { RequireAuth, RequirePermission } from "../features/auth/RequireAuth.tsx";
import { NotFoundPage } from "../pages/NotFoundPage.tsx";
import { PlannedPage } from "../pages/PlannedPage.tsx";
import { SystemPage } from "../pages/SystemPage.tsx";
import { EquipmentListPage } from "../features/equipment/EquipmentListPage.tsx";
import { FleetListPage } from "../features/fleet/FleetListPage.tsx";
import { OrderDetailPage } from "../features/maintenance/OrderDetailPage.tsx";
import { OrderFormPage } from "../features/maintenance/OrderFormPage.tsx";
import { OrdersListPage } from "../features/maintenance/OrdersListPage.tsx";
import { ReliabilityPage } from "../features/maintenance/ReliabilityPage.tsx";
import { VesselDetailPage } from "../features/fleet/VesselDetailPage.tsx";
import { VesselFormPage } from "../features/fleet/VesselFormPage.tsx";
import { AppLayout } from "./AppLayout.tsx";

// The dashboard brings the chart library; it is downloaded only when the page is opened.
const EquipmentDetailPage = lazy(() =>
  import("../features/equipment/EquipmentDetailPage.tsx").then((module) => ({
    default: module.EquipmentDetailPage,
  })),
);
const DashboardPage = lazy(() =>
  import("../features/dashboard/DashboardPage.tsx").then((module) => ({
    default: module.DashboardPage,
  })),
);

// Module pages arrive in step 4.11 of the MVP plan (PROJECT_STATUS.md).
const MODULES = [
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

function guard(permission: string, page: ReactElement) {
  return <RequirePermission permission={permission}>{page}</RequirePermission>;
}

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
        <Route path="fleet">
          <Route index element={guard("vessels:read", <FleetListPage />)} />
          <Route path="new" element={guard("vessels:write", <VesselFormPage />)} />
          <Route path=":code" element={guard("vessels:read", <VesselDetailPage />)} />
          <Route path=":code/edit" element={guard("vessels:write", <VesselFormPage />)} />
        </Route>
        <Route path="equipment">
          <Route index element={guard("equipment:read", <EquipmentListPage />)} />
          <Route
            path=":code"
            element={guard(
              "equipment:read",
              <Suspense fallback={<LoadingState label="Loading the equipment" />}>
                <EquipmentDetailPage />
              </Suspense>,
            )}
          />
        </Route>
        <Route path="maintenance">
          <Route index element={guard("maintenance:read", <OrdersListPage />)} />
          <Route path="new" element={guard("maintenance:write", <OrderFormPage />)} />
          <Route path="reliability" element={guard("maintenance:read", <ReliabilityPage />)} />
          <Route path="orders/:code" element={guard("maintenance:read", <OrderDetailPage />)} />
          <Route path="orders/:code/edit" element={guard("maintenance:write", <OrderFormPage />)} />
        </Route>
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
