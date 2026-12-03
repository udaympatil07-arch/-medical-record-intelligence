import { useEffect, useMemo, useState, type ReactNode } from 'react';
import {
  AlertTriangle,
  BookMarked,
  CalendarClock,
  CheckCircle2,
  Eye,
  Filter,
  GitCompare,
  HelpCircle,
  RefreshCw,
  Scale,
  ShieldCheck,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EvidenceTrail, SourceMarker } from '@/components/ui/EvidenceTrail';
import { Select, Textarea } from '@/components/ui/FormControls';
import { EmptyState, ProcessingState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { WorkspaceStateGate } from '@/components/ui/WorkspaceStateGate';
import { Tabs, type TabOption } from '@/components/ui/Tabs';
import { useToast } from '@/components/ui/Toast';
import { getReviewStatusLabel } from '@/services/mediTraceAdapter';
import type { AlertType, ClinicalAlert, ReviewStatus } from '@/types/clinical';
import { cn } from '@/lib/cn';

type RadarTab = 'radar' | 'followups' | 'normalization' | 'knowledge';

const alertTypeLabels: Record<AlertType, string> = {
  allergy_conflict: 'Allergy Conflict',
  drug_interaction: 'Drug–Drug Check',
  medication_discrepancy: 'Medication Discrepancy',
  lab_unit_mismatch: 'Lab Unit & Delta',
  lab_trend_anomaly: 'Lab Anomaly',
  missing_followup: 'Missing Follow-Up',
  duplicate_record: 'Duplicate Record',
  outdated_prescription: 'Outdated Prescription',
  identity_mismatch: 'Identity Mismatch',
  data_gap: 'Data Gap',
  diagnostic_context: 'Context / Negation Check',
};

function highlightExactExcerpt(pageText: string, excerpt: string): ReactNode {
  if (!excerpt || !pageText.includes(excerpt)) return pageText;
  const idx = pageText.indexOf(excerpt);
  return (
    <>
      {pageText.slice(0, idx)}
      <mark className="evidence-mark">{excerpt}</mark>
      {pageText.slice(idx + excerpt.length)}
    </>
  );
}

export function ReconciliationRadarPage({
  onNavigate,
  onOpenAddPatient,
}: {
  onNavigate: (route: NavRouteId) => void;
  onOpenAddPatient?: () => void;
}) {
  const {
    snapshot,
    isLoadingBackend,
    backendError,
    activePatientId,
    setActivePatientId,
    selectedAlertId,
    setSelectedAlertId,
    setSelectedDocumentId,
    setSelectedFactId,
    isReEvaluating,
    lastReEvaluationLabel,
    reviewAlert,
    triggerMockReEvaluation,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<RadarTab>('radar');
  const [scope, setScope] = useState<'active' | 'all'>('active');
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [reviewNote, setReviewNote] = useState('');
  const [focusedRefIdx, setFocusedRefIdx] = useState(0);

  const activePatient = snapshot.patients.find((p) => p.id === activePatientId) ?? snapshot.patients[0];

  const visibleAlerts = useMemo(() => {
    return snapshot.alerts.filter((a) => {
      if (scope === 'active' && a.patientId !== (activePatient?.id ?? '')) return false;
      if (typeFilter !== 'all' && a.type !== typeFilter) return false;
      if (statusFilter !== 'all' && a.reviewStatus !== statusFilter) return false;
      return true;
    });
  }, [snapshot.alerts, scope, activePatient?.id, typeFilter, statusFilter]);

  const inspectedAlert =
    visibleAlerts.find((a) => a.id === selectedAlertId) ?? visibleAlerts[0] ?? null;

  // Selecting an alert automatically focuses its primary source document & fact
  const handleSelectAlert = (alert: ClinicalAlert) => {
    setSelectedAlertId(alert.id);
    setFocusedRefIdx(0);
    if (alert.evidenceRefs[0]) {
      setSelectedDocumentId(alert.evidenceRefs[0].documentId);
    }
    if (alert.relatedFactIds[0]) {
      setSelectedFactId(alert.relatedFactIds[0]);
    }
    if (scope === 'all' && alert.patientId !== activePatientId) {
      setActivePatientId(alert.patientId);
    }
  };

  useEffect(() => {
    setFocusedRefIdx(0);
    if (inspectedAlert?.evidenceRefs[0]) {
      setSelectedDocumentId(inspectedAlert.evidenceRefs[0].documentId);
    }
    if (inspectedAlert?.relatedFactIds[0]) {
      setSelectedFactId(inspectedAlert.relatedFactIds[0]);
    }
  }, [inspectedAlert?.id, setSelectedDocumentId, setSelectedFactId]);

  const inspectedKnowledgeRef = inspectedAlert?.knowledgeRefId
    ? snapshot.knowledgeRefs.find((k) => k.id === inspectedAlert.knowledgeRefId)
    : null;

  const inspectedFacts = useMemo(() => {
    if (!inspectedAlert) return [];
    return snapshot.facts
      .filter((f) => inspectedAlert.relatedFactIds.includes(f.id))
      .sort((a, b) => a.date.localeCompare(b.date));
  }, [inspectedAlert, snapshot.facts]);

  if (isLoadingBackend || backendError || !activePatient) {
    return <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />;
  }

  const focusedRef =
    inspectedAlert?.evidenceRefs[focusedRefIdx] ?? inspectedAlert?.evidenceRefs[0] ?? null;
  const focusedDoc = focusedRef
    ? snapshot.documents.find((d) => d.id === focusedRef.documentId)
    : undefined;
  const focusedPage = focusedDoc?.pages.find((p) => p.pageNumber === focusedRef?.pageNumber);

  const patientFollowUps = snapshot.followUps.filter((f) =>
    scope === 'active' ? f.patientId === activePatient.id : true
  );

  const patientFacts = snapshot.facts.filter((f) =>
    scope === 'active' ? f.patientId === activePatient.id : true
  );

  const tabs: TabOption<RadarTab>[] = [
    { id: 'radar', label: 'Error Radar & Contradictions', count: visibleAlerts.length, icon: <AlertTriangle className="h-3.5 w-3.5" /> },
    { id: 'followups', label: 'Missing Follow-Up Finder', count: patientFollowUps.length, icon: <HelpCircle className="h-3.5 w-3.5" /> },
    { id: 'normalization', label: 'Normalisation & Context Guard', count: patientFacts.length, icon: <Scale className="h-3.5 w-3.5" /> },
    { id: 'knowledge', label: 'Knowledge Layer Fixtures', count: snapshot.knowledgeRefs.length, icon: <BookMarked className="h-3.5 w-3.5" /> },
  ];

  const handleReviewAction = (status: ReviewStatus) => {
    if (!inspectedAlert) return;
    reviewAlert(inspectedAlert.id, status, 'Dr. Reviewer (Demo)', reviewNote);
    setReviewNote('');
    pushToast({
      tone: 'success',
      title: `Alert marked "${getReviewStatusLabel(status)}"`,
      description: 'Audit trail updated and mock re-evaluation triggered.',
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Reconciliation Engine • {activePatient.name} ({activePatient.mrn})
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Medical Record Error Radar
          </h1>
          <p className="mt-1 max-w-3xl text-sm text-[#64736F]">
            Selecting any alert links its timeline observation, exact supporting source passage, deterministic rule fixture, and review decision. Priority reflects review urgency, never clinical diagnosis.
          </p>
        </div>
        <Button
          variant="outline-teal"
          size="sm"
          onClick={() => {
            triggerMockReEvaluation(activePatient.id, 'manual Error Radar re-evaluation');
            pushToast({
              tone: 'info',
              title: 'Dynamic re-evaluation simulated',
              description: `Checked ${activePatient.name}'s latest facts & uploads.`,
            });
          }}
          icon={<RefreshCw className={cn('h-3.5 w-3.5', isReEvaluating && 'animate-spin')} />}
        >
          Run Mock Re-Evaluation
        </Button>
      </div>

      {isReEvaluating ? (
        <ProcessingState
          title="Dynamic Conflict Re-Evaluation Running (Mock)…"
          progress={78}
          stepLabel={`Checking updated facts, follow-ups, and unit normalisations (${lastReEvaluationLabel})`}
        />
      ) : null}

      {/* Compact Scope & Filter Bar */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#D9E1DC] bg-white p-3.5 sm:grid-cols-4 sm:items-end">
        <Select
          label="Patient Scope"
          value={scope}
          onChange={(e) => setScope(e.target.value as 'active' | 'all')}
        >
          <option value="active">Active Chart ({activePatient.name})</option>
          <option value="all">All Fictional Patients</option>
        </Select>
        <Select
          label="Issue Category"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
        >
          <option value="all">All Categories</option>
          {Object.entries(alertTypeLabels).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </Select>
        <Select
          label="Review Status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="all">All Statuses</option>
          <option value="open">Open for review</option>
          <option value="confirmed">Confirmed</option>
          <option value="false_positive">False positive</option>
          <option value="intentional">Intentional / accepted</option>
          <option value="resolved">Resolved</option>
        </Select>
        <div className="flex items-center gap-1.5 pb-2 text-xs text-[#64736F]">
          <Filter className="h-3.5 w-3.5 shrink-0" />
          <span className="truncate">Checked: {lastReEvaluationLabel}</span>
        </div>
      </div>

      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {/* Tab 1: Connected Alert Queue + Inspection Pane */}
      {activeTab === 'radar' ? (
        visibleAlerts.length === 0 ? (
          <EmptyState
            title="No alerts match the selected filters"
            description="Adjust category or review status filters, or switch scope to All Fictional Patients."
          />
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left: Crisp Hairline-Separated Alert Ledger */}
            <Card className="lg:col-span-5 h-fit overflow-hidden">
              <div className="border-b border-[#E6ECE8] bg-[#F9FBF9] px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#64736F]">
                  Surfaced Items ({visibleAlerts.length})
                </p>
              </div>
              <div className="divide-y divide-[#E6ECE8]">
                {visibleAlerts.map((alert) => {
                  const pt = snapshot.patients.find((p) => p.id === alert.patientId);
                  const selected = inspectedAlert?.id === alert.id;
                  return (
                    <button
                      key={alert.id}
                      type="button"
                      onClick={() => handleSelectAlert(alert)}
                      className={cn(
                        'w-full px-4 py-3.5 text-left transition-colors cursor-pointer',
                        'focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#142B29]',
                        selected
                          ? 'border-l-4 border-l-[#C2D94E] bg-[#EFF5D4]/40'
                          : 'border-l-4 border-l-transparent bg-white hover:bg-[#F9FBF9]'
                      )}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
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
                          {alert.reviewPriority.toUpperCase()} priority
                        </Badge>
                        <Badge tone={alert.reviewStatus === 'open' ? 'uncertain' : 'resolved'}>
                          {getReviewStatusLabel(alert.reviewStatus)}
                        </Badge>
                      </div>
                      <h3 className="mt-2 text-sm font-semibold text-[#142B29]">{alert.title}</h3>
                      <p className="mt-1 text-xs text-[#64736F] line-clamp-2">{alert.summary}</p>
                      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] text-[#64736F]">
                        <span>
                          {pt?.name} · {alertTypeLabels[alert.type]}
                        </span>
                        <span className="tabular-nums">
                          {alert.evidenceRefs[0]?.documentId} p.{alert.evidenceRefs[0]?.pageNumber ?? 1}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </Card>

            {/* Right: Visibly Connected Alert -> Timeline Event -> Source Evidence */}
            <div className="lg:col-span-7">
              {inspectedAlert ? (
                <Card className="border-[#C4CFC9]">
                  <CardHeader className="bg-[#F9FBF9]">
                    <div className="space-y-2 w-full">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge
                            tone={
                              inspectedAlert.reviewPriority === 'high'
                                ? 'high'
                                : inspectedAlert.reviewPriority === 'medium'
                                ? 'medium'
                                : 'low'
                            }
                            showDefaultIcon
                          >
                            {inspectedAlert.reviewPriority.toUpperCase()} review priority
                          </Badge>
                          <Badge tone="navy">{alertTypeLabels[inspectedAlert.type]}</Badge>
                          <Badge tone={inspectedAlert.reviewStatus === 'open' ? 'uncertain' : 'resolved'}>
                            {getReviewStatusLabel(inspectedAlert.reviewStatus)}
                          </Badge>
                        </div>
                        <Button
                          variant="outline-teal"
                          size="sm"
                          onClick={() => {
                            if (focusedRef) setSelectedDocumentId(focusedRef.documentId);
                            onNavigate('evidence');
                          }}
                          icon={<Eye className="h-3.5 w-3.5" />}
                        >
                          Full Evidence &amp; Duel
                        </Button>
                      </div>
                      <CardTitle className="text-lg">{inspectedAlert.title}</CardTitle>

                      {/* Signature 4-node connected trail */}
                      <EvidenceTrail
                        compact
                        activeStage="issue"
                        sourceLabel={focusedRef?.documentTitle ?? 'Source Document'}
                        sourceMeta={focusedRef ? `p.${focusedRef.pageNumber}` : undefined}
                        factLabel={inspectedFacts[0]?.normalizedTerm ?? 'Related Record Entry'}
                        factMeta={inspectedFacts[0]?.date}
                        issueLabel={alertTypeLabels[inspectedAlert.type]}
                        issueTone={inspectedAlert.reviewPriority}
                        reviewLabel={getReviewStatusLabel(inspectedAlert.reviewStatus)}
                        reviewTone={inspectedAlert.reviewStatus === 'open' ? 'open' : 'resolved'}
                        onClickSource={() => {
                          if (focusedRef) setSelectedDocumentId(focusedRef.documentId);
                          onNavigate('evidence');
                        }}
                        onClickFact={() => {
                          setActivePatientId(inspectedAlert.patientId);
                          onNavigate('patient');
                        }}
                      />
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-5">
                    {/* Explanation */}
                    <div className="space-y-2 text-xs">
                      <p className="font-semibold uppercase tracking-wide text-[#64736F]">
                        What Appears Inconsistent &amp; Why Flagged
                      </p>
                      <p className="text-sm leading-6 text-[#132321]">{inspectedAlert.summary}</p>
                      <p className="border-l-2 border-[#C4CFC9] pl-3 text-xs leading-5 text-[#64736F]">
                        {inspectedAlert.whyFlagged}
                      </p>
                    </div>

                    {/* Connected Timeline Events */}
                    <div className="space-y-2 border-t border-[#E6ECE8] pt-4">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#64736F]">
                          <CalendarClock className="h-3.5 w-3.5 text-[#142B29]" />
                          Connected Timeline Events ({inspectedFacts.length})
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setActivePatientId(inspectedAlert.patientId);
                            onNavigate('patient');
                          }}
                          className="text-xs font-medium text-[#142B29] underline decoration-[#C2D94E] decoration-2 underline-offset-4 hover:bg-[#EFF5D4]/60 rounded px-1 cursor-pointer"
                        >
                          Open Patient Timeline →
                        </button>
                      </div>
                      {inspectedFacts.length > 0 ? (
                        <div className="divide-y divide-[#E6ECE8] rounded-lg border border-[#D9E1DC] bg-[#F9FBF9]">
                          {inspectedFacts.map((f) => (
                            <div key={f.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 text-xs">
                              <div>
                                <span className="font-mono font-semibold text-[#142B29]">{f.date}</span>
                                <span className="mx-2 text-[#879793]">·</span>
                                <span className="font-semibold text-[#132321]">{f.normalizedTerm}</span>
                                <span className="ml-2 font-mono text-[#142B29]">
                                  {f.correctedValue ?? f.value} {f.unit ?? ''}
                                </span>
                              </div>
                              <Badge tone="neutral">
                                {f.temporalContext} / {f.diagnosticContext.replace('_', ' ')}
                              </Badge>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-[#64736F]">
                          Document-level verification alert (header demographic or duplicate check).
                        </p>
                      )}
                    </div>

                    {/* Focused Live Source Passage Preview */}
                    <div className="space-y-2.5 border-t border-[#E6ECE8] pt-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold uppercase tracking-wide text-[#64736F]">
                          Focused Source Reference ({inspectedAlert.evidenceRefs.length})
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {inspectedAlert.evidenceRefs.map((ref, idx) => (
                            <SourceMarker
                              key={`${ref.documentId}-${idx}`}
                              docTitle={ref.roleLabel}
                              pageNumber={ref.pageNumber}
                              highlighted={idx === focusedRefIdx}
                              onClick={() => {
                                setFocusedRefIdx(idx);
                                setSelectedDocumentId(ref.documentId);
                              }}
                            />
                          ))}
                        </div>
                      </div>

                      {focusedRef ? (
                        <div className="rounded-lg border border-[#C4CFC9] bg-[#F9FBF9] p-4 space-y-2 transition-all duration-150">
                          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                            <span className="font-semibold text-[#142B29]">
                              {focusedRef.roleLabel}: {focusedRef.documentTitle}
                            </span>
                            <span className="font-mono text-[11px] text-[#64736F]">
                              {focusedDoc?.date} · Page {focusedRef.pageNumber} · Synthetic Preview
                            </span>
                          </div>
                          <div className="whitespace-pre-line rounded border border-[#E6ECE8] bg-white p-3.5 font-mono text-xs leading-6 text-[#132321]">
                            {focusedPage
                              ? highlightExactExcerpt(
                                  focusedPage.translatedEnglishText ?? focusedPage.rawText,
                                  focusedRef.excerpt
                                )
                              : highlightExactExcerpt(focusedRef.excerpt, focusedRef.excerpt)}
                          </div>
                        </div>
                      ) : null}
                    </div>

                    {/* Uncertainty & Knowledge Layer */}
                    <div className="grid grid-cols-1 gap-3 border-t border-[#E6ECE8] pt-4 md:grid-cols-2">
                      <div className="rounded-lg border border-dashed border-[#B5C2BC] bg-[#EEF2F4] p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#142B29]">Confidence &amp; Uncertainty</span>
                          <span className="font-mono font-semibold text-[#142B29]">
                            {Math.round(inspectedAlert.confidenceScore * 100)}%
                          </span>
                        </div>
                        <p className="mt-1 leading-5 text-[#64736F]">
                          {inspectedAlert.uncertaintyExplanation}
                        </p>
                      </div>

                      {inspectedKnowledgeRef ? (
                        <div className="rounded-lg border border-[#BCD7F0] bg-[#E7F1FA]/60 p-3 text-xs">
                          <div className="flex items-center justify-between gap-1">
                            <span className="flex items-center gap-1 font-semibold text-[#142B29]">
                              <ShieldCheck className="h-3.5 w-3.5 text-[#1F6FB2]" />
                              {inspectedKnowledgeRef.ruleCode}
                            </span>
                            <Badge tone="low">Demo Fixture</Badge>
                          </div>
                          <p className="mt-1 font-medium text-[#132321]">{inspectedKnowledgeRef.title}</p>
                          <p className="mt-0.5 text-[11px] text-[#64736F]">{inspectedKnowledgeRef.fixtureDisclaimer}</p>
                        </div>
                      ) : (
                        <div className="rounded-lg border border-[#D9E1DC] bg-[#F9FBF9] p-3 text-xs">
                          <p className="font-semibold text-[#142B29]">Suggested Verification</p>
                          <p className="mt-1 leading-5 text-[#64736F]">
                            {inspectedAlert.suggestedVerification}
                          </p>
                        </div>
                      )}
                    </div>

                    {/* Review Controls */}
                    <div className="space-y-3 border-t border-[#E6ECE8] pt-4">
                      <Textarea
                        label="Reviewer Rationale / Audit Note"
                        rows={2}
                        value={reviewNote}
                        onChange={(e) => setReviewNote(e.target.value)}
                        placeholder="Add clinician review note (recorded in local audit trail)…"
                      />
                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={() => handleReviewAction('confirmed')}
                          icon={<CheckCircle2 className="h-3.5 w-3.5" />}
                        >
                          Confirm Issue
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handleReviewAction('intentional')}
                        >
                          Mark Intentional
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handleReviewAction('false_positive')}
                        >
                          False Positive
                        </Button>
                        <Button
                          variant="outline-teal"
                          size="sm"
                          onClick={() => handleReviewAction('resolved')}
                        >
                          Mark Resolved
                        </Button>
                      </div>
                      {inspectedAlert.reviewedBy ? (
                        <p className="text-xs text-[#2E7D32]">
                          Last reviewed by <strong>{inspectedAlert.reviewedBy}</strong> at {inspectedAlert.reviewedAt}
                          {inspectedAlert.reviewNote ? ` — "${inspectedAlert.reviewNote}"` : ''}
                        </p>
                      ) : null}
                    </div>
                  </CardContent>
                </Card>
              ) : null}
            </div>
          </div>
        )
      ) : null}

      {/* Tab 2: Missing Follow-Up Finder */}
      {activeTab === 'followups' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Missing Follow-Up Finder</CardTitle>
              <CardDescription>
                Ordered tests or specialist recommendations where &ldquo;No result found in the records reviewed&rdquo; — never assuming the patient failed to complete them.
              </CardDescription>
            </div>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {patientFollowUps.map((fu) => {
              const pt = snapshot.patients.find((p) => p.id === fu.patientId);
              const doc = snapshot.documents.find((d) => d.id === fu.sourceDocId);
              return (
                <div
                  key={fu.id}
                  className="flex flex-wrap items-start justify-between gap-4 px-5 py-4 hover:bg-[#F9FBF9]"
                >
                  <div className="space-y-1.5 max-w-3xl">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="medium" showDefaultIcon>
                        No result found in the records reviewed
                      </Badge>
                      <span className="text-xs font-semibold text-[#142B29]">{pt?.name}</span>
                      <span className="font-mono text-xs text-[#64736F]">
                        Ordered {fu.orderedDate} · Window {fu.expectedWindow}
                      </span>
                    </div>
                    <h3 className="text-sm font-semibold text-[#142B29]">{fu.orderedItem}</h3>
                    <p className="rounded bg-[#FFF0A6]/70 px-2.5 py-1 font-mono text-xs text-[#132321]">
                      &ldquo;{fu.sourceExcerpt}&rdquo;
                    </p>
                  </div>
                  <SourceMarker
                    docTitle={doc?.title ?? fu.sourceDocId}
                    pageNumber={fu.pageNumber}
                    onClick={() => {
                      setSelectedDocumentId(fu.sourceDocId);
                      onNavigate('evidence');
                    }}
                  />
                </div>
              );
            })}
          </div>
        </Card>
      ) : null}

      {/* Tab 3: Normalisation & Context Guard */}
      {activeTab === 'normalization' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Terminology &amp; Clinical Unit Normalisation</CardTitle>
                <CardDescription>
                  Original source wording and native units preserved alongside normalised values.
                </CardDescription>
              </div>
            </CardHeader>
            <div className="divide-y divide-[#E6ECE8]">
              {patientFacts.map((f) => (
                <div key={f.id} className="px-5 py-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[#142B29]">{f.normalizedTerm}</span>
                    <Badge tone="navy">{f.codeSystem}</Badge>
                  </div>
                  <p className="text-[#64736F]">
                    Original wording: <span className="text-[#132321]">&ldquo;{f.rawWording}&rdquo;</span>
                  </p>
                  <p className="font-mono text-[#142B29]">
                    Original: {f.value} {f.unit ?? ''}
                    {f.normalizedValue ? `  →  Normalised: ${f.normalizedValue} ${f.normalizedUnit}` : ''}
                  </p>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Negative, Suspected &amp; Family-History Guardrails</CardTitle>
                <CardDescription>
                  Keeps &ldquo;no diabetes&rdquo;, &ldquo;suspected&rdquo;, and &ldquo;family history&rdquo; distinct from confirmed diagnoses.
                </CardDescription>
              </div>
              <GitCompare className="h-4 w-4 text-[#142B29]" />
            </CardHeader>
            <CardContent className="space-y-3">
              {patientFacts
                .filter(
                  (f) =>
                    ['family_history', 'negated', 'suspected', 'ruled_out', 'discontinued'].includes(
                      f.diagnosticContext
                    ) || f.temporalContext === 'discontinued'
                )
                .map((f) => (
                  <div
                    key={f.id}
                    className="rounded-lg border border-dashed border-[#B5C2BC] bg-[#EEF2F4] p-3.5 text-xs space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone="uncertain" showDefaultIcon>
                        Diagnostic Context: {f.diagnosticContext.replace('_', ' ')}
                      </Badge>
                      <Badge tone="neutral">Temporal: {f.temporalContext}</Badge>
                    </div>
                    <p className="font-semibold text-[#142B29]">{f.normalizedTerm}</p>
                    <p className="text-[#132321]">&ldquo;{f.sourceExcerpt}&rdquo;</p>
                    <p className="text-[11px] text-[#64736F]">{f.confidenceRationale}</p>
                  </div>
                ))}
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Tab 4: Knowledge Layer Fixtures */}
      {activeTab === 'knowledge' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Verified Medical Knowledge Layer UI (Demo Fixtures)</CardTitle>
              <CardDescription>
                Deterministic rule fixtures supporting reconciliation alerts. Real guideline and drug databases require backend integration.
              </CardDescription>
            </div>
            <Badge tone="uncertain">Synthetic Rule Fixtures Only</Badge>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {snapshot.knowledgeRefs.map((kref) => (
              <div key={kref.id} className="px-5 py-4 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-[#142B29]">{kref.ruleCode}</span>
                    <h3 className="text-sm font-semibold text-[#142B29]">{kref.title}</h3>
                  </div>
                  <Badge tone="low">Demo Fixture</Badge>
                </div>
                <p className="text-xs font-medium text-[#64736F]">{kref.category}</p>
                <p className="text-xs leading-5 text-[#132321]">{kref.summary}</p>
                <p className="text-[11px] italic text-[#64736F]">{kref.fixtureDisclaimer}</p>
              </div>
            ))}
          </div>
        </Card>
      ) : null}

      <UncertaintyNotice
        title="Reconciliation Boundary"
        description="Alerts indicate possible inconsistencies or missing records across synthetic fixtures. They are not validated clinical severity scores or medical advice."
      />
    </div>
  );
}
