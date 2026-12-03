import {
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Clock,
  FolderUp,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EvidenceTrail, SourceMarker } from '@/components/ui/EvidenceTrail';
import { ProcessingState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { WorkspaceStateGate } from '@/components/ui/WorkspaceStateGate';
import { useToast } from '@/components/ui/Toast';
import { getReviewStatusLabel } from '@/services/mediTraceAdapter';
import { cn } from '@/lib/cn';

interface DashboardPageProps {
  onNavigate: (route: NavRouteId) => void;
  onOpenAddPatient?: () => void;
}

export function DashboardPage({ onNavigate, onOpenAddPatient }: DashboardPageProps) {
  const {
    snapshot,
    isLoadingBackend,
    backendError,
    activePatientId,
    setActivePatientId,
    setSelectedAlertId,
    setSelectedDocumentId,
    setSelectedFactId,
    isReEvaluating,
    lastReEvaluationLabel,
    triggerMockReEvaluation,
    retryFailedDocument,
    resetDemoState,
  } = useMediTrace();
  const { pushToast } = useToast();

  if (isLoadingBackend || backendError || snapshot.patients.length === 0) {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
          <div>
            <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
              Medical Record Intelligence • Live Review Desk
            </p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
              Clinical Record Review Overview
            </h1>
          </div>
        </div>
        <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />
      </div>
    );
  }

  const activePatient = snapshot.patients.find((p) => p.id === activePatientId) ?? snapshot.patients[0];
  const activePatientDocs = snapshot.documents.filter((d) => d.patientId === activePatient.id);
  const activePatientAlerts = snapshot.alerts.filter(
    (a) => a.patientId === activePatient.id && a.reviewStatus === 'open'
  );
  const leadAlert = activePatientAlerts[0] ?? snapshot.alerts.find((a) => a.patientId === activePatient.id);
  const leadFact = leadAlert?.relatedFactIds[0]
    ? snapshot.facts.find((f) => f.id === leadAlert.relatedFactIds[0])
    : snapshot.facts.find((f) => f.patientId === activePatient.id);

  const openAlerts = snapshot.alerts.filter((a) => a.reviewStatus === 'open');
  const failedDocs = snapshot.documents.filter((d) => d.processingStatus === 'failed');
  const activeIdWarning = snapshot.identityWarnings.find(
    (w) => w.patientId === activePatient.id && w.status === 'quarantined_pending_review'
  );

  const openPatientWorkspace = (patientId: string, route: NavRouteId = 'patient') => {
    setActivePatientId(patientId);
    const firstDoc = snapshot.documents.find((d) => d.patientId === patientId);
    const firstAlert = snapshot.alerts.find((a) => a.patientId === patientId);
    if (firstDoc) setSelectedDocumentId(firstDoc.id);
    if (firstAlert) setSelectedAlertId(firstAlert.id);
    onNavigate(route);
  };

  const traceAlertEvidence = (alertId: string) => {
    const alert = snapshot.alerts.find((a) => a.id === alertId);
    if (!alert) return;
    setActivePatientId(alert.patientId);
    setSelectedAlertId(alert.id);
    if (alert.evidenceRefs[0]) {
      setSelectedDocumentId(alert.evidenceRefs[0].documentId);
    }
    if (alert.relatedFactIds[0]) {
      setSelectedFactId(alert.relatedFactIds[0]);
    }
    onNavigate('evidence');
  };

  return (
    <div className="space-y-5">
      {/* Compact Workspace Header & Corpus Tally */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Evidence-First Review Desk • {snapshot.patients.length} Charts • {snapshot.documents.length} Documents • {openAlerts.length} Open Review Items
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Clinical Record Review Overview
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              triggerMockReEvaluation(activePatient.id, 'manual overview check');
              pushToast({
                tone: 'info',
                title: 'Conflict analysis started',
                description: 'Re-checking active chart via FastAPI conflict engine.',
              });
            }}
            icon={<RefreshCw className={cn('h-3.5 w-3.5', isReEvaluating && 'animate-spin')} />}
          >
            Re-check chart
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              resetDemoState();
              pushToast({
                tone: 'success',
                title: 'Workspace refreshed',
                description: 'Reloaded patient records and findings from FastAPI.',
              });
            }}
            icon={<RotateCcw className="h-3.5 w-3.5" />}
          >
            Refresh
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => onNavigate('upload')}
            icon={<FolderUp className="h-3.5 w-3.5" />}
          >
            Upload Documents
          </Button>
        </div>
      </div>

      {isReEvaluating ? (
        <ProcessingState
          title="Running Conflict & Allergy Reconciliation…"
          progress={72}
          stepLabel={`Analyzing normalized medications, labs, and allergy links (${lastReEvaluationLabel})`}
        />
      ) : null}

      {/* Central Active Patient Dossier & Evidence Trail Focus */}
      <section aria-labelledby="active-chart-heading">
        <Card className="border-[#C4CFC9]">
          <div className="border-b border-[#E6ECE8] bg-[#F9FBF9] px-5 py-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#64736F]">
                    Active Patient Focus
                  </span>
                  <Badge tone="teal">Active Chart</Badge>
                  {activeIdWarning ? (
                    <Badge tone="high" showDefaultIcon>
                      Quarantined ID Mismatch
                    </Badge>
                  ) : null}
                </div>
                <div className="flex flex-wrap items-baseline gap-3">
                  <h2 id="active-chart-heading" className="text-xl font-bold text-[#142B29]">
                    {activePatient.name}
                  </h2>
                  <span className="font-mono text-xs text-[#64736F]">
                    {activePatient.mrn} • DOB {activePatient.dob} ({activePatient.age}y {activePatient.sex[0]}) • {activePatient.primaryFacility}
                  </span>
                </div>
                <p className="max-w-3xl text-sm text-[#132321]">{activePatient.summaryHeadline}</p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="navy"
                  size="sm"
                  onClick={() => openPatientWorkspace(activePatient.id, 'patient')}
                  icon={<ArrowRight className="h-3.5 w-3.5" />}
                >
                  Open Patient Workspace
                </Button>
                <Button
                  variant="outline-teal"
                  size="sm"
                  onClick={() => openPatientWorkspace(activePatient.id, 'radar')}
                >
                  Error Radar ({activePatientAlerts.length})
                </Button>
              </div>
            </div>

            {/* Record Completeness & Missing Domains Inline Bar */}
            <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-[#E6ECE8] pt-3 text-xs">
              <div className="flex items-center gap-2.5 min-w-[220px]">
                <span className="font-medium text-[#64736F]">Completeness:</span>
                <div className="h-2 w-28 overflow-hidden rounded-full bg-[#E2E8E4]">
                  <div
                    className="h-full rounded-full bg-[#142B29]"
                    style={{ width: `${activePatient.completenessScore}%` }}
                  />
                </div>
                <span className="font-mono font-semibold text-[#142B29] tabular-nums">
                  {activePatient.completenessScore}%
                </span>
              </div>
              <span className="font-mono text-[#64736F]">
                {activePatientDocs.length} indexed source doc(s)
              </span>
              {activePatient.missingDomains.length > 0 ? (
                <span className="text-[#64736F]">
                  <strong className="font-medium text-[#142B29]">Gaps:</strong>{' '}
                  {activePatient.missingDomains.join(' · ')}
                </span>
              ) : null}
            </div>
          </div>

          {/* Signature Visual Trail for the Active Patient's Lead Finding */}
          {leadAlert ? (
            <div className="px-5 py-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[#64736F]">
                  Lead Evidence Trail for {activePatient.name}
                </span>
                <button
                  type="button"
                  onClick={() => traceAlertEvidence(leadAlert.id)}
                  className="text-xs font-medium text-[#142B29] underline decoration-[#C2D94E] decoration-2 underline-offset-4 hover:bg-[#EFF5D4]/60 rounded px-1 cursor-pointer"
                >
                  Inspect full passage &amp; duel →
                </button>
              </div>
              <EvidenceTrail
                sourceLabel={leadAlert.evidenceRefs[0]?.documentTitle ?? 'Source Document'}
                sourceMeta={`p.${leadAlert.evidenceRefs[0]?.pageNumber ?? 1}`}
                factLabel={leadFact?.normalizedTerm ?? 'Extracted Observation'}
                factMeta={leadFact ? `${leadFact.correctedValue ?? leadFact.value} ${leadFact.unit ?? ''}`.trim() : undefined}
                issueLabel={leadAlert.title}
                issueTone={leadAlert.reviewPriority}
                reviewLabel={getReviewStatusLabel(leadAlert.reviewStatus)}
                reviewTone={leadAlert.reviewStatus === 'open' ? 'open' : 'resolved'}
                onClickSource={() => traceAlertEvidence(leadAlert.id)}
                onClickFact={() => openPatientWorkspace(activePatient.id, 'patient')}
                onClickIssue={() => openPatientWorkspace(activePatient.id, 'radar')}
              />
            </div>
          ) : null}
        </Card>
      </section>

      {/* Main Two-Column Review Desk */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left: Priority Review Queue (Hairline Ledger, Not Nested Cards) */}
        <Card className="xl:col-span-8">
          <CardHeader>
            <div>
              <CardTitle>Cross-Chart Review Queue</CardTitle>
              <CardDescription>
                Items surfaced for clinician verification, anchored to their source page. Priority reflects evidence &amp; uncertainty, not diagnosis.
              </CardDescription>
            </div>
            <Button variant="outline-teal" size="sm" onClick={() => onNavigate('radar')}>
              Open Error Radar ({openAlerts.length})
            </Button>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {openAlerts.length === 0 ? (
              <div className="flex items-center gap-2 p-6 text-sm text-[#2E7D32]">
                <CheckCircle2 className="h-4 w-4" />
                <span>All alerts in the synthetic corpus have been reviewed.</span>
              </div>
            ) : (
              openAlerts.map((alert) => {
                const pt = snapshot.patients.find((p) => p.id === alert.patientId);
                const primaryRef = alert.evidenceRefs[0];
                const isActivePt = alert.patientId === activePatient.id;
                return (
                  <div
                    key={alert.id}
                    className={cn(
                      'flex flex-col gap-2.5 px-5 py-3.5 transition-colors hover:bg-[#F9FBF9] sm:flex-row sm:items-center sm:justify-between',
                      isActivePt && 'bg-[#F4F7F4]/60'
                    )}
                  >
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge
                          tone={
                            alert.reviewPriority === 'high'
                              ? 'high'
                              : alert.reviewPriority === 'medium'
                              ? 'medium'
                              : 'low'
                          }
                          showDefaultIcon
                        >
                          {alert.reviewPriority.toUpperCase()} review priority
                        </Badge>
                        <span className="text-xs font-semibold text-[#142B29]">
                          {pt?.name}
                        </span>
                        <span className="font-mono text-[11px] text-[#64736F]">
                          {pt?.mrn}
                        </span>
                      </div>
                      <p className="text-sm font-semibold text-[#132321]">{alert.title}</p>
                      <p className="text-xs text-[#64736F] leading-5">{alert.summary}</p>
                      {primaryRef ? (
                        <div className="pt-0.5 flex flex-wrap items-center gap-2">
                          <SourceMarker
                            docTitle={primaryRef.documentTitle}
                            pageNumber={primaryRef.pageNumber}
                            onClick={() => traceAlertEvidence(alert.id)}
                          />
                          {alert.evidenceRefs.length > 1 ? (
                            <span className="font-mono text-[11px] text-[#64736F]">
                              +{alert.evidenceRefs.length - 1} more source
                            </span>
                          ) : null}
                        </div>
                      ) : null}
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setActivePatientId(alert.patientId);
                          setSelectedAlertId(alert.id);
                          if (primaryRef) setSelectedDocumentId(primaryRef.documentId);
                          onNavigate('radar');
                        }}
                      >
                        Review
                      </Button>
                      <Button
                        variant="outline-teal"
                        size="sm"
                        onClick={() => traceAlertEvidence(alert.id)}
                      >
                        Trace Source
                      </Button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Card>

        {/* Right Rail: Patient Roster + OCR Gate + Recent Evolution Spine */}
        <div className="space-y-6 xl:col-span-4">
          {/* Fictional Patient Charts Switcher */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Fictional Patient Charts</CardTitle>
                <CardDescription>Switch chart focus or jump straight to workspace</CardDescription>
              </div>
            </CardHeader>
            <div className="divide-y divide-[#E6ECE8]">
              {snapshot.patients.map((patient) => {
                const pOpen = snapshot.alerts.filter(
                  (a) => a.patientId === patient.id && a.reviewStatus === 'open'
                );
                const pHigh = pOpen.filter((a) => a.reviewPriority === 'high').length;
                const isSelected = patient.id === activePatient.id;
                return (
                  <div
                    key={patient.id}
                    className={cn(
                      'px-4 py-3 transition-colors',
                      isSelected ? 'bg-[#EFF5D4]/45 border-l-3 border-l-[#C2D94E]' : 'hover:bg-[#F9FBF9]'
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => setActivePatientId(patient.id)}
                        className="text-left cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29] rounded"
                      >
                        <p className="text-sm font-semibold text-[#142B29]">{patient.name}</p>
                        <p className="font-mono text-[11px] text-[#64736F]">
                          {patient.mrn} • {patient.age}y {patient.sex[0]}
                        </p>
                      </button>
                      {pHigh > 0 ? (
                        <Badge tone="high" showDefaultIcon>
                          {pHigh} high
                        </Badge>
                      ) : pOpen.length > 0 ? (
                        <Badge tone="medium" showDefaultIcon>
                          {pOpen.length} open
                        </Badge>
                      ) : (
                        <Badge tone="resolved" showDefaultIcon>
                          Clear
                        </Badge>
                      )}
                    </div>
                    <div className="mt-2 flex items-center justify-between gap-3">
                      <div className="flex flex-1 items-center gap-2">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[#E2E8E4]">
                          <div
                            className="h-full rounded-full bg-[#142B29]"
                            style={{ width: `${patient.completenessScore}%` }}
                          />
                        </div>
                        <span className="font-mono text-[11px] text-[#64736F] tabular-nums">
                          {patient.completenessScore}%
                        </span>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => openPatientWorkspace(patient.id, 'patient')}
                      >
                        Workspace →
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {/* OCR Failures & Quarantined Identity Guardrails */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Integrity &amp; Ingestion Gate</CardTitle>
                <CardDescription>OCR quality failures and demographic quarantine holds</CardDescription>
              </div>
              <ShieldAlert className="h-4 w-4 text-[#142B29]" />
            </CardHeader>
            <CardContent className="space-y-3">
              {failedDocs.length > 0 ? (
                failedDocs.map((doc) => {
                  const pt = snapshot.patients.find((p) => p.id === doc.patientId);
                  return (
                    <div
                      key={doc.id}
                      className="rounded-lg border border-[#F5C2BF] bg-[#FDECEA] p-3"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-start gap-2">
                          <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-[#C62828]" />
                          <div>
                            <p className="text-xs font-semibold text-[#9E1C1C]">
                              OCR Failed: {doc.title}
                            </p>
                            <p className="text-[11px] text-[#7F1D1D]">
                              {pt?.name} • {Math.round(doc.ocrConfidence * 100)}% confidence
                            </p>
                          </div>
                        </div>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            retryFailedDocument(doc.id);
                            pushToast({
                              tone: 'success',
                              title: 'Simulated OCR retry succeeded',
                              description: `${doc.title} recovered with contrast normalization.`,
                            });
                          }}
                          icon={<RefreshCw className="h-3 w-3" />}
                        >
                          Retry
                        </Button>
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="flex items-center gap-2 rounded-lg border border-[#BBE0BE] bg-[#E8F5E9] p-2.5 text-xs text-[#1E5622]">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>All queued documents completed simulated OCR.</span>
                </div>
              )}

              <div className="flex items-center justify-between border-t border-[#E6ECE8] pt-2.5 text-xs text-[#64736F]">
                <span>Quarantined identity warnings</span>
                <span className="font-mono font-semibold text-[#142B29] tabular-nums">
                  {snapshot.identityWarnings.filter((w) => w.status === 'quarantined_pending_review').length}
                </span>
              </div>
            </CardContent>
          </Card>

          {/* Recent Record Evolution Spine */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Recent Record Evolution</CardTitle>
                <CardDescription>Latest timeline updates across synthetic charts</CardDescription>
              </div>
              <Clock className="h-4 w-4 text-[#64736F]" />
            </CardHeader>
            <CardContent className="space-y-3">
              {snapshot.evolutionChanges.slice(0, 4).map((chg) => {
                const pt = snapshot.patients.find((p) => p.id === chg.patientId);
                return (
                  <div key={chg.id} className="relative border-l-2 border-[#C4CFC9] pl-3.5">
                    <span className="absolute -left-[5px] top-1.5 h-2 w-2 rounded-full bg-[#142B29]" />
                    <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[#64736F]">
                      <span className="font-mono">{chg.date}</span>
                      <span>·</span>
                      <span className="font-medium text-[#142B29]">{pt?.name}</span>
                      <Badge tone={chg.changeType === 'flagged' ? 'high' : chg.changeType === 'superseded' ? 'medium' : 'teal'}>
                        {chg.changeType}
                      </Badge>
                    </div>
                    <p className="mt-0.5 text-xs font-semibold text-[#132321]">{chg.title}</p>
                    <p className="mt-0.5 text-xs text-[#64736F]">{chg.afterText}</p>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </div>
      </div>

      <UncertaintyNotice
        title="Frontend Prototype Boundary"
        description="All patients, documents, OCR confidence scores, and reconciliation alerts are synthetic fixtures processed by a local frontend adapter. Backend OCR (PyMuPDF/Tesseract), extraction, and clinical knowledge services are owned by teammates."
      />
    </div>
  );
}
