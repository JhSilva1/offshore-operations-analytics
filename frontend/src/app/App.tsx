import { Suspense, lazy } from "react";
import type { ReactElement } from "react";
import { Route, Routes } from "react-router";

import { LoadingState } from "../components/ui/states.tsx";

import { LoginPage } from "../features/auth/LoginPage.tsx";
import { RequireAuth, RequirePermission } from "../features/auth/RequireAuth.tsx";
import { NotFoundPage } from "../pages/NotFoundPage.tsx";
import { SystemPage } from "../pages/SystemPage.tsx";
import { EquipmentListPage } from "../features/equipment/EquipmentListPage.tsx";
import { FleetListPage } from "../features/fleet/FleetListPage.tsx";
import { OrderDetailPage } from "../features/maintenance/OrderDetailPage.tsx";
import { OrderFormPage } from "../features/maintenance/OrderFormPage.tsx";
import { OrdersListPage } from "../features/maintenance/OrdersListPage.tsx";
import { AlertsPage } from "../features/alerts/AlertsPage.tsx";
import { AuditPage } from "../features/audit/AuditPage.tsx";
import { HseEventsPage } from "../features/hse/HseEventsPage.tsx";
import { HsePage } from "../features/hse/HsePage.tsx";
import { ReliabilityPage } from "../features/maintenance/ReliabilityPage.tsx";
import { MissionDetailPage } from "../features/missions/MissionDetailPage.tsx";
import { MissionPerformancePage } from "../features/missions/MissionPerformancePage.tsx";
import { MissionsListPage } from "../features/missions/MissionsListPage.tsx";
import { MissionTimelinePage } from "../features/missions/MissionTimelinePage.tsx";
import { VesselDetailPage } from "../features/fleet/VesselDetailPage.tsx";
import { VesselFormPage } from "../features/fleet/VesselFormPage.tsx";
import { AppLayout } from "./AppLayout.tsx";

// The dashboard brings the chart library; it is downloaded only when the page is opened.
const EquipmentDetailPage = lazy(() =>
  import("../features/equipment/EquipmentDetailPage.tsx").then((module) => ({
    default: module.EquipmentDetailPage,
  })),
);
const FuelPage = lazy(() =>
  import("../features/fuel/FuelPage.tsx").then((module) => ({ default: module.FuelPage })),
);
const CostsPage = lazy(() =>
  import("../features/costs/CostsPage.tsx").then((module) => ({ default: module.CostsPage })),
);
const AssistantPage = lazy(() =>
  import("../features/assistant/AssistantPage.tsx").then((module) => ({
    default: module.AssistantPage,
  })),
);
const DashboardPage = lazy(() =>
  import("../features/dashboard/DashboardPage.tsx").then((module) => ({
    default: module.DashboardPage,
  })),
);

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
        <Route path="missions">
          <Route index element={guard("missions:read", <MissionsListPage />)} />
          <Route path="timeline" element={guard("missions:read", <MissionTimelinePage />)} />
          <Route path="performance" element={guard("missions:read", <MissionPerformancePage />)} />
          <Route path=":code" element={guard("missions:read", <MissionDetailPage />)} />
        </Route>
        <Route path="hse">
          <Route index element={guard("hse:read", <HsePage />)} />
          <Route path="events" element={guard("hse:read", <HseEventsPage />)} />
        </Route>
        <Route path="audit" element={guard("audit:read", <AuditPage />)} />
        <Route path="alerts" element={guard("alerts:read", <AlertsPage />)} />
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
        <Route
          path="fuel"
          element={guard(
            "fuel:read",
            <Suspense fallback={<LoadingState label="Loading fuel" />}>
              <FuelPage />
            </Suspense>,
          )}
        />
        <Route
          path="costs"
          element={guard(
            "costs:read",
            <Suspense fallback={<LoadingState label="Loading costs" />}>
              <CostsPage />
            </Suspense>,
          )}
        />
        <Route
          path="assistant"
          element={
            <Suspense fallback={<LoadingState label="Loading the assistant" />}>
              <AssistantPage />
            </Suspense>
          }
        />
        <Route path="system" element={<SystemPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
