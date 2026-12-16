import { PageHeader } from "../components/ui/PageHeader.tsx";
import { SystemStatusCard } from "../features/system-status/SystemStatusCard.tsx";

export function SystemPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="System status"
        description="Whether the backend API and its PostgreSQL database answer. Checked every 15 seconds."
      />
      <div className="max-w-md">
        <SystemStatusCard />
      </div>
    </div>
  );
}
