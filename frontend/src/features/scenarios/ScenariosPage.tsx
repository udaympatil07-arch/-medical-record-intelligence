import { BarChart3, FolderUp, LayoutDashboard } from 'lucide-react';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { EmptyState, UncertaintyNotice } from '@/components/ui/StatePanels';

export function ScenariosPage({ onNavigate }: { onNavigate: (route: NavRouteId) => void }) {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Live Workspace Mode
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Scenarios &amp; Guided Walkthrough
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Hardcoded demo patients and walkthrough fixtures have been removed so all workspace views operate strictly on live backend data.
          </p>
        </div>
        <Badge tone="teal">No Hardcoded Fixtures</Badge>
      </div>

      <EmptyState
        title="No static demo scenarios loaded"
        description="Add a patient record and upload clinical documents, or run the isolated evaluation harness to inspect conflict detection performance."
        action={
          <div className="flex flex-wrap items-center justify-center gap-2">
            <Button
              variant="primary"
              size="md"
              onClick={() => onNavigate('dashboard')}
              icon={<LayoutDashboard className="h-4 w-4" />}
            >
              Open Dashboard
            </Button>
            <Button
              variant="outline-teal"
              size="md"
              onClick={() => onNavigate('upload')}
              icon={<FolderUp className="h-4 w-4" />}
            >
              Upload Documents
            </Button>
            <Button
              variant="secondary"
              size="md"
              onClick={() => onNavigate('benchmarks')}
              icon={<BarChart3 className="h-4 w-4" />}
            >
              Validation &amp; Benchmarks
            </Button>
          </div>
        }
      />

      <UncertaintyNotice
        title="Isolated Evaluation Dataset"
        description="Synthetic ground-truth evaluation runs in a dedicated isolated in-memory database when triggered from Validation & Benchmarks without seeding your workspace."
      />
    </div>
  );
}
