import { FolderUp, UserPlus } from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/StatePanels';

interface WorkspaceStateGateProps {
  onOpenAddPatient?: () => void;
  onNavigate?: (route: NavRouteId) => void;
}

export function WorkspaceStateGate({ onOpenAddPatient, onNavigate }: WorkspaceStateGateProps) {
  const { isLoadingBackend, backendError, snapshot, retryBackendConnection } = useMediTrace();

  if (isLoadingBackend) {
    return (
      <LoadingState
        title="Loading clinical workspace…"
        description="Connecting to FastAPI backend and loading patient charts."
      />
    );
  }

  if (backendError) {
    return (
      <ErrorState
        title="FastAPI Backend Unreachable"
        description={`${backendError} Start the backend server (uvicorn app.main:app --port 8000) and retry.`}
        onRetry={() => void retryBackendConnection()}
        retryLabel="Retry connection"
      />
    );
  }

  if (snapshot.patients.length === 0) {
    return (
      <EmptyState
        title="No patients yet"
        description="No patients yet. Add a patient or upload a document to begin reviewing records and detecting conflicts."
        action={
          <div className="flex flex-wrap items-center justify-center gap-2">
            {onOpenAddPatient ? (
              <Button
                variant="primary"
                size="md"
                onClick={onOpenAddPatient}
                icon={<UserPlus className="h-4 w-4" />}
              >
                Add Patient
              </Button>
            ) : null}
            {onNavigate ? (
              <Button
                variant="outline-teal"
                size="md"
                onClick={() => onNavigate('upload')}
                icon={<FolderUp className="h-4 w-4" />}
              >
                Upload Documents
              </Button>
            ) : null}
          </div>
        }
      />
    );
  }

  return null;
}
