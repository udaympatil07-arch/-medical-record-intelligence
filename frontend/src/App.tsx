import { useState } from 'react';
import { AppShell, type NavRouteId, type ShellPatientSummary } from '@/components/layout/AppShell';
import { AddPatientDialog } from '@/components/ui/AddPatientDialog';
import { ToastProvider } from '@/components/ui/Toast';
import { MediTraceProvider, useMediTrace } from '@/context/MediTraceContext';
import { LandingPage } from '@/features/landing/LandingPage';
import { DashboardPage } from '@/features/dashboard/DashboardPage';
import { UploadPage } from '@/features/documents/UploadPage';
import { LibrarySearchPage } from '@/features/documents/LibrarySearchPage';
import { PatientWorkspacePage } from '@/features/patient/PatientWorkspacePage';
import { ReconciliationRadarPage } from '@/features/radar/ReconciliationRadarPage';
import { EvidenceAuditPage } from '@/features/evidence/EvidenceAuditPage';
import { CollaborationPortalPage } from '@/features/collaboration/CollaborationPortalPage';
import { ScenariosPage } from '@/features/scenarios/ScenariosPage';
import { BenchmarksPage } from '@/features/benchmarks/BenchmarksPage';

function MediTraceAppContent() {
  const [showLanding, setShowLanding] = useState(true);
  const [activeRoute, setActiveRoute] = useState<NavRouteId>('dashboard');
  const [addPatientOpen, setAddPatientOpen] = useState(false);
  const { snapshot, activePatientId, setActivePatientId, isLiveBackend, backendModeLabel } =
    useMediTrace();

  const shellPatients: ShellPatientSummary[] = snapshot.patients.map((p) => {
    const openAlertsCount = snapshot.alerts.filter(
      (a) => a.patientId === p.id && a.reviewStatus === 'open'
    ).length;
    const hasIdentityWarning = snapshot.identityWarnings.some(
      (w) => w.patientId === p.id && w.status === 'quarantined_pending_review'
    );
    return {
      id: p.id,
      name: p.name,
      mrn: p.mrn,
      ageLabel: `${p.age}y`,
      openAlertsCount,
      hasIdentityWarning,
    };
  });

  const totalOpenAlerts = snapshot.alerts.filter((a) => a.reviewStatus === 'open').length;

  const handleOpenApp = (targetRoute: NavRouteId = 'dashboard') => {
    setActiveRoute(targetRoute);
    setShowLanding(false);
    window.scrollTo({ top: 0, behavior: 'auto' });
  };

  if (showLanding) {
    return <LandingPage onOpenApp={handleOpenApp} />;
  }

  const openAddPatient = () => setAddPatientOpen(true);

  return (
    <>
      <AppShell
        activeRoute={activeRoute}
        onNavigate={setActiveRoute}
        onReturnToLanding={() => {
          setShowLanding(true);
          window.scrollTo({ top: 0, behavior: 'auto' });
        }}
        patients={shellPatients}
        activePatientId={activePatientId}
        onSelectPatient={setActivePatientId}
        onOpenAddPatient={openAddPatient}
        totalOpenAlerts={totalOpenAlerts}
        isLiveBackend={isLiveBackend}
        backendModeLabel={backendModeLabel}
      >
        {activeRoute === 'dashboard' ? (
          <DashboardPage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'patient' ? (
          <PatientWorkspacePage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'upload' ? (
          <UploadPage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'library' ? (
          <LibrarySearchPage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'radar' ? (
          <ReconciliationRadarPage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'evidence' ? (
          <EvidenceAuditPage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'collaboration' ? (
          <CollaborationPortalPage onNavigate={setActiveRoute} onOpenAddPatient={openAddPatient} />
        ) : null}
        {activeRoute === 'scenarios' ? <ScenariosPage onNavigate={setActiveRoute} /> : null}
        {activeRoute === 'benchmarks' ? <BenchmarksPage /> : null}
      </AppShell>

      <AddPatientDialog
        open={addPatientOpen}
        onClose={() => setAddPatientOpen(false)}
      />
    </>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <MediTraceProvider>
        <MediTraceAppContent />
      </MediTraceProvider>
    </ToastProvider>
  );
}
