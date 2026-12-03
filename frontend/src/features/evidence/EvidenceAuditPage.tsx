import { useMemo, useState, type ReactNode } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Edit3,
  FileText,
  GitCommit,
  GitCompare,
  History,
  Languages,
  Network,
  Sparkles,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Dialog } from '@/components/ui/Dialog';
import { EvidenceTrail, SourceMarker } from '@/components/ui/EvidenceTrail';
import { Input, Select, Textarea } from '@/components/ui/FormControls';
import { EmptyState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { WorkspaceStateGate } from '@/components/ui/WorkspaceStateGate';
import { Tabs, type TabOption } from '@/components/ui/Tabs';
import { useToast } from '@/components/ui/Toast';
import { PatientKnowledgeGraph } from '@/features/evidence/PatientKnowledgeGraph';
import type { NavRouteId } from '@/components/layout/AppShell';
import { getReviewStatusLabel } from '@/services/mediTraceAdapter';
import type { ClinicalDocument, ReviewStatus } from '@/types/clinical';

type EvidenceTabId = 'viewer' | 'duel' | 'constellation' | 'graph' | 'audit';

function renderHighlightedPassage(text: string, targets: string[]): ReactNode {
  const validTargets = targets.filter((t) => t && text.includes(t));
  if (validTargets.length === 0) return text;

  const target = validTargets[0];
  const idx = text.indexOf(target);
  if (idx === -1) return text;

  return (
    <>
      {text.slice(0, idx)}
      <mark className="evidence-mark">{target}</mark>
      {text.slice(idx + target.length)}
    </>
  );
}

export function EvidenceAuditPage({
  onNavigate,
  onOpenAddPatient,
}: {
  onNavigate?: (route: NavRouteId) => void;
  onOpenAddPatient?: () => void;
}) {
  const {
    snapshot,
    isLoadingBackend,
    backendError,
    activePatientId,
    selectedDocumentId,
    setSelectedDocumentId,
    selectedFactId,
    setSelectedFactId,
    selectedAlertId,
    setSelectedAlertId,
    reviewAlert,
    correctFact,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<EvidenceTabId>('viewer');
  const [selectedPageNum, setSelectedPageNum] = useState<number>(1);
  const [showTranslated, setShowTranslated] = useState<boolean>(true);
  const [highlightFocus, setHighlightFocus] = useState<'alert' | 'fact'>('alert');
  const [auditTypeFilter, setAuditTypeFilter] = useState<string>('all');
  const [auditDocFilter, setAuditDocFilter] = useState<string>('all');

  const [correctModalOpen, setCorrectModalOpen] = useState(false);
  const [correctedValueInput, setCorrectedValueInput] = useState('');
  const [correctionReason, setCorrectionReason] = useState('');
  const [reviewerName, setReviewerName] = useState('Clinician Reviewer');

  const patient = snapshot.patients.find((p) => p.id === activePatientId) ?? snapshot.patients[0];
  const patientDocs = patient ? snapshot.documents.filter((d) => d.patientId === patient.id) : [];
  const patientFacts = patient ? snapshot.facts.filter((f) => f.patientId === patient.id) : [];
  const patientAlerts = patient ? snapshot.alerts.filter((a) => a.patientId === patient.id) : [];
  const patientAudit = useMemo(
    () => (patient ? snapshot.auditEvents.filter((a) => a.patientId === patient.id) : []),
    [patient, snapshot.auditEvents]
  );

  const activeDoc: ClinicalDocument | undefined =
    patientDocs.find((d) => d.id === selectedDocumentId) ?? patientDocs[0];
  const activeAlert =
    patientAlerts.find((a) => a.id === selectedAlertId) ?? patientAlerts[0];
  const activeFact =
    patientFacts.find((f) => f.id === selectedFactId) ?? patientFacts[0];

  const activePage =
    activeDoc?.pages.find((p) => p.pageNumber === selectedPageNum) ?? activeDoc?.pages[0];

  // Yellow highlight is applied strictly for the selected alert OR selected fact passage
  const surgicalHighlights = useMemo(() => {
    if (!activeDoc) return [];
    if (highlightFocus === 'fact' && activeFact && activeFact.documentId === activeDoc.id) {
      return [activeFact.sourceExcerpt];
    }
    if (activeAlert) {
      const alertMatches = activeAlert.evidenceRefs
        .filter((r) => r.documentId === activeDoc.id && r.pageNumber === (activePage?.pageNumber ?? 1))
        .map((r) => r.excerpt);
      if (alertMatches.length > 0) return alertMatches;
    }
    if (activeFact && activeFact.documentId === activeDoc.id && activeFact.pageNumber === (activePage?.pageNumber ?? 1)) {
      return [activeFact.sourceExcerpt];
    }
    return [];
  }, [highlightFocus, activeDoc, activePage, activeAlert, activeFact]);

  const filteredAudit = useMemo(() => {
    return patientAudit.filter((evt) => {
      if (auditTypeFilter !== 'all' && evt.eventType !== auditTypeFilter) return false;
      if (
        auditDocFilter !== 'all' &&
        evt.relatedEntityId !== auditDocFilter &&
        !evt.details.includes(auditDocFilter)
      ) {
        return false;
      }
      return true;
    });
  }, [patientAudit, auditTypeFilter, auditDocFilter]);

  if (isLoadingBackend || backendError || !patient) {
    return <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />;
  }

  const openCorrectionModal = (factId: string) => {
    const f = patientFacts.find((item) => item.id === factId);
    if (!f) return;
    setSelectedFactId(f.id);
    setCorrectedValueInput(f.correctedValue ?? f.value);
    setCorrectionReason('');
    setCorrectModalOpen(true);
  };

  const handleAlertDecision = (alertId: string, status: ReviewStatus) => {
    reviewAlert(alertId, status, reviewerName, 'Reviewed inside Evidence & Audit Explorer');
    pushToast({
      tone: 'success',
      title: `Alert marked "${getReviewStatusLabel(status)}"`,
      description: 'Constellation, audit log, and mock re-evaluation updated.',
    });
  };

  const tabs: TabOption<EvidenceTabId>[] = [
    { id: 'viewer', label: 'Source-Page Viewer', icon: <FileText className="h-3.5 w-3.5" /> },
    { id: 'duel', label: 'Evidence Duel', icon: <GitCompare className="h-3.5 w-3.5" /> },
    { id: 'constellation', label: 'Evidence Constellation', icon: <GitCommit className="h-3.5 w-3.5" /> },
    { id: 'graph', label: 'Knowledge Graph', icon: <Network className="h-3.5 w-3.5" /> },
    { id: 'audit', label: 'Audit Trail', count: patientAudit.length, icon: <History className="h-3.5 w-3.5" /> },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Provenance &amp; Verification • {patient.name} ({patient.mrn})
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Evidence, Graph &amp; Clinical Audit Explorer
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Trace any flagged issue back to its synthetic source page, compare conflicting passages side by side, and log human review or mock fact corrections.
          </p>
        </div>
        {activeFact ? (
          <Button
            variant="outline-teal"
            size="sm"
            onClick={() => openCorrectionModal(activeFact.id)}
            icon={<Edit3 className="h-3.5 w-3.5" />}
          >
            Correct Selected Fact (Mock)
          </Button>
        ) : null}
      </div>

      {/* Connected Evidence Trail Strip */}
      <EvidenceTrail
        activeStage="source"
        sourceLabel={activeDoc?.title ?? 'Source Document'}
        sourceMeta={activeDoc ? `Page ${activePage?.pageNumber ?? 1} of ${activeDoc.pageCount}` : undefined}
        factLabel={activeFact?.normalizedTerm ?? 'Selected Fact'}
        factMeta={activeFact ? `${activeFact.correctedValue ?? activeFact.value} ${activeFact.unit ?? ''}`.trim() : undefined}
        issueLabel={activeAlert?.title ?? 'No open issue selected'}
        issueTone={activeAlert?.reviewPriority ?? 'neutral'}
        reviewLabel={activeAlert ? getReviewStatusLabel(activeAlert.reviewStatus) : 'Ready for review'}
        reviewTone={activeAlert && activeAlert.reviewStatus !== 'open' ? 'resolved' : 'open'}
        onClickSource={() => setActiveTab('viewer')}
        onClickFact={() => activeFact && openCorrectionModal(activeFact.id)}
        onClickIssue={() => setActiveTab('duel')}
      />

      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {/* Tab 1: Calm Paper-Like Source-Page Evidence Viewer */}
      {activeTab === 'viewer' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left: Clean Document-Reading Area */}
          <Card className="lg:col-span-7 border-[#C4CFC9]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6ECE8] bg-[#F9FBF9] px-5 py-3.5">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-sm font-semibold text-[#142B29]">
                    {activeDoc?.title ?? 'Synthetic Source-Page Preview'}
                  </h2>
                  <Badge tone="uncertain">Synthetic Preview — No Real PDF</Badge>
                </div>
                <p className="mt-0.5 font-mono text-[11px] text-[#64736F]">
                  {activeDoc?.facility} · {activeDoc?.date} · OCR {Math.round((activeDoc?.ocrConfidence ?? 0) * 100)}%
                </p>
              </div>
              <div className="flex items-center gap-1.5">
                {activeDoc?.pages.map((p) => (
                  <button
                    key={p.pageNumber}
                    type="button"
                    onClick={() => setSelectedPageNum(p.pageNumber)}
                    className={`rounded border px-2.5 py-1 font-mono text-xs cursor-pointer transition-colors ${
                      (activePage?.pageNumber ?? 1) === p.pageNumber
                        ? 'border-[#142B29] bg-[#142B29] text-white'
                        : 'border-[#D9E1DC] bg-white text-[#142B29] hover:border-[#142B29]'
                    }`}
                  >
                    p.{p.pageNumber}
                  </button>
                ))}
              </div>
            </div>

            <CardContent className="space-y-4">
              {/* Selector Strip */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Select
                  label="Source Document"
                  value={activeDoc?.id ?? ''}
                  onChange={(e) => {
                    setSelectedDocumentId(e.target.value);
                    setSelectedPageNum(1);
                  }}
                >
                  {patientDocs.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.title} ({d.date})
                    </option>
                  ))}
                </Select>

                <Select
                  label="Focus Supporting Fact"
                  value={activeFact?.id ?? ''}
                  onChange={(e) => {
                    const f = patientFacts.find((item) => item.id === e.target.value);
                    if (f) {
                      setSelectedFactId(f.id);
                      setSelectedDocumentId(f.documentId);
                      setSelectedPageNum(f.pageNumber);
                      setHighlightFocus('fact');
                    }
                  }}
                >
                  {patientFacts.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.normalizedTerm} (p.{f.pageNumber})
                    </option>
                  ))}
                </Select>
              </div>

              {/* Clean Paper-Like Reading Sheet */}
              {activePage ? (
                <div className="rounded-lg border border-[#D9E1DC] bg-white shadow-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E6ECE8] px-5 py-2.5 text-xs text-[#64736F]">
                    <span className="font-semibold text-[#142B29]">{activePage.sectionTitle}</span>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1.5 text-[11px]">
                        <span className="inline-block h-2.5 w-2.5 rounded-xs bg-[#FFF0A6] border border-[#D9B43A]" />
                        Highlight: {highlightFocus === 'alert' ? 'Selected Alert' : 'Selected Fact'}
                      </span>
                    </div>
                  </div>

                  {activePage.originalLanguageText ? (
                    <div className="flex items-center justify-between gap-2 border-b border-[#E6ECE8] bg-[#E7F1FA]/50 px-5 py-2">
                      <span className="flex items-center gap-1.5 text-xs font-medium text-[#142B29]">
                        <Languages className="h-4 w-4 text-[#1F6FB2]" />
                        Multilingual Source ({activeDoc?.language})
                      </span>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setShowTranslated((v) => !v)}
                      >
                        {showTranslated ? `Show Original ${activeDoc?.language}` : 'Show English Preview'}
                      </Button>
                    </div>
                  ) : null}

                  <article className="whitespace-pre-line px-6 py-6 font-mono text-[13px] leading-7 text-[#132321] max-w-[68ch]">
                    {renderHighlightedPassage(
                      activePage.originalLanguageText
                        ? showTranslated
                          ? activePage.translatedEnglishText ?? activePage.rawText
                          : activePage.originalLanguageText
                        : activePage.rawText,
                      surgicalHighlights
                    )}
                  </article>

                  <div className="border-t border-[#E6ECE8] bg-[#F9FBF9] px-5 py-2 text-[11px] text-[#64736F] flex flex-wrap justify-between gap-2">
                    <span>Document ID: {activeDoc?.id} · Page {activePage.pageNumber}</span>
                    <span>
                      {surgicalHighlights.length > 0
                        ? 'Yellow highlight marks only the supporting excerpt for the active focus.'
                        : 'Select an evidence reference or fact on this page to highlight its passage.'}
                    </span>
                  </div>
                </div>
              ) : (
                <EmptyState title="No source pages available" description="Select a document from the dropdown." />
              )}
            </CardContent>
          </Card>

          {/* Right: Evidence-Linked Explanation & Fact Provenance */}
          <div className="space-y-5 lg:col-span-5">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Evidence-Linked Explanation</CardTitle>
                  <CardDescription>
                    Click any source marker below to focus and highlight its passage in the reader
                  </CardDescription>
                </div>
                <Sparkles className="h-4 w-4 text-[#142B29]" />
              </CardHeader>
              <CardContent className="space-y-4">
                {activeAlert ? (
                  <>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge
                        tone={
                          activeAlert.reviewPriority === 'high'
                            ? 'high'
                            : activeAlert.reviewPriority === 'medium'
                            ? 'medium'
                            : 'low'
                        }
                        showDefaultIcon
                      >
                        {activeAlert.reviewPriority.toUpperCase()} review priority
                      </Badge>
                      <Badge tone={activeAlert.reviewStatus === 'open' ? 'uncertain' : 'resolved'}>
                        {getReviewStatusLabel(activeAlert.reviewStatus)}
                      </Badge>
                    </div>
                    <h3 className="text-sm font-semibold text-[#142B29]">{activeAlert.title}</h3>
                    <p className="text-xs leading-5 text-[#132321]">{activeAlert.summary}</p>
                    <p className="border-l-2 border-[#C4CFC9] pl-3 text-xs leading-5 text-[#64736F]">
                      {activeAlert.whyFlagged}
                    </p>

                    <div className="space-y-2 border-t border-[#E6ECE8] pt-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64736F]">
                        Focus Supporting Source Passage
                      </p>
                      <div className="space-y-1.5">
                        {activeAlert.evidenceRefs.map((ref, i) => {
                          const isFocused =
                            ref.documentId === activeDoc?.id &&
                            ref.pageNumber === (activePage?.pageNumber ?? 1);
                          return (
                            <button
                              key={`${ref.documentId}-${i}`}
                              type="button"
                              onClick={() => {
                                setHighlightFocus('alert');
                                setSelectedDocumentId(ref.documentId);
                                setSelectedPageNum(ref.pageNumber);
                              }}
                              className={`w-full rounded-lg border p-2.5 text-left text-xs transition-colors cursor-pointer ${
                                isFocused
                                  ? 'border-[#D9B43A] bg-[#FFF0A6]/35'
                                  : 'border-[#D9E1DC] bg-white hover:border-[#142B29]'
                              }`}
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-semibold text-[#142B29]">{ref.roleLabel}</span>
                                <span className="font-mono text-[#64736F]">p.{ref.pageNumber}</span>
                              </div>
                              <p className="mt-0.5 text-[#64736F]">{ref.documentTitle}</p>
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2 border-t border-[#E6ECE8] pt-3">
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => handleAlertDecision(activeAlert.id, 'confirmed')}
                      >
                        Confirm
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => handleAlertDecision(activeAlert.id, 'intentional')}
                      >
                        Intentional
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => handleAlertDecision(activeAlert.id, 'false_positive')}
                      >
                        False Positive
                      </Button>
                      <Button
                        variant="outline-teal"
                        size="sm"
                        onClick={() => handleAlertDecision(activeAlert.id, 'resolved')}
                      >
                        Resolve
                      </Button>
                    </div>
                  </>
                ) : (
                  <EmptyState title="No alert selected" description="Select an alert in the Error Radar to view its explanation." />
                )}
              </CardContent>
            </Card>

            {activeFact ? (
              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>Selected Fact Provenance</CardTitle>
                    <CardDescription>Original and mock-corrected values stay visible</CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <p className="font-semibold text-[#142B29]">{activeFact.normalizedTerm}</p>
                  <div className="border-l-2 border-[#142B29] pl-3 font-mono space-y-1">
                    <p>
                      Original: <strong>{activeFact.value} {activeFact.unit ?? ''}</strong>
                    </p>
                    {activeFact.correctedValue ? (
                      <p className="text-[#2E7D32]">
                        Corrected (Mock): <strong>{activeFact.correctedValue}</strong> ({activeFact.correctionReason})
                      </p>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="outline-teal"
                      size="sm"
                      onClick={() => openCorrectionModal(activeFact.id)}
                      icon={<Edit3 className="h-3.5 w-3.5" />}
                    >
                      Edit / Correct Fact (Mock)
                    </Button>
                    <SourceMarker
                      docTitle="Highlight Fact"
                      pageNumber={activeFact.pageNumber}
                      highlighted={highlightFocus === 'fact'}
                      onClick={() => {
                        setHighlightFocus('fact');
                        setSelectedDocumentId(activeFact.documentId);
                        setSelectedPageNum(activeFact.pageNumber);
                      }}
                    />
                  </div>
                </CardContent>
              </Card>
            ) : null}
          </div>
        </div>
      ) : null}

      {/* Tab 2: Evidence Duel */}
      {activeTab === 'duel' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Evidence Duel — Side-by-Side Source Comparison</CardTitle>
              <CardDescription>
                Compare the exact supporting passages side by side from their source pages.
              </CardDescription>
            </div>
            <Select
              value={activeAlert?.id ?? ''}
              onChange={(e) => setSelectedAlertId(e.target.value)}
              className="max-w-sm"
            >
              {patientAlerts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.title}
                </option>
              ))}
            </Select>
          </CardHeader>
          <CardContent>
            {activeAlert && activeAlert.evidenceRefs.length > 0 ? (
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                {activeAlert.evidenceRefs.map((ref, idx) => {
                  const doc = patientDocs.find((d) => d.id === ref.documentId);
                  const page = doc?.pages.find((p) => p.pageNumber === ref.pageNumber);
                  return (
                    <div key={`${ref.documentId}-${idx}`} className="rounded-lg border border-[#C4CFC9] bg-[#F9FBF9] p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge tone={idx === 0 ? 'navy' : 'high'}>{ref.roleLabel}</Badge>
                        <span className="font-mono text-xs text-[#64736F]">
                          {doc?.date} · Page {ref.pageNumber}
                        </span>
                      </div>
                      <h3 className="text-sm font-semibold text-[#142B29]">{ref.documentTitle}</h3>
                      <p className="text-xs text-[#64736F]">
                        {doc?.facility} · {doc?.language} · {doc?.versionLabel}
                      </p>
                      <div className="whitespace-pre-line rounded border border-[#D9E1DC] bg-white p-4 font-mono text-xs leading-6 text-[#132321]">
                        {page
                          ? renderHighlightedPassage(
                              page.translatedEnglishText ?? page.rawText,
                              [ref.excerpt]
                            )
                          : renderHighlightedPassage(ref.excerpt, [ref.excerpt])}
                      </div>
                    </div>
                  );
                })}
                {activeAlert.evidenceRefs.length === 1 ? (
                  <div className="flex flex-col justify-center rounded-lg border border-dashed border-[#B5C2BC] bg-[#EEF2F4] p-6 text-center">
                    <p className="text-sm font-semibold text-[#142B29]">
                      No Matching Follow-Up Passage Found in Records Reviewed
                    </p>
                    <p className="mt-1 text-xs text-[#64736F]">
                      Comparison slot remains open because no subsequent completion report appears in the uploaded packet.
                    </p>
                  </div>
                ) : null}
              </div>
            ) : (
              <EmptyState title="Select an alert with source references" description="Choose an alert above to compare its evidence passages." />
            )}
          </CardContent>
        </Card>
      ) : null}

      {/* Tab 3: Evidence Constellation */}
      {activeTab === 'constellation' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Evidence Constellation: Document → Fact → Alert → Decision</CardTitle>
              <CardDescription>
                Connected provenance chain showing how human review decisions trace to source excerpts.
              </CardDescription>
            </div>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {patientAlerts.map((alert) => {
              const linkedFacts = patientFacts.filter((f) => alert.relatedFactIds.includes(f.id));
              return (
                <div key={alert.id} className="p-5">
                  <div className="grid grid-cols-1 items-center gap-3 lg:grid-cols-11">
                    <div className="space-y-1.5 lg:col-span-3">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-[#64736F]">
                        1. Source Document(s)
                      </p>
                      {alert.evidenceRefs.map((ref, i) => (
                        <div key={i} className="border-l-2 border-[#142B29] pl-2.5 text-xs">
                          <p className="font-semibold text-[#142B29]">{ref.documentTitle}</p>
                          <p className="font-mono text-[11px] text-[#64736F]">Page {ref.pageNumber}</p>
                        </div>
                      ))}
                    </div>

                    <div className="hidden justify-center lg:flex lg:col-span-1">
                      <ArrowRight className="h-4 w-4 text-[#142B29]" />
                    </div>

                    <div className="space-y-1.5 lg:col-span-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-[#142B29]">
                        2. Extracted Fact(s)
                      </p>
                      {linkedFacts.length > 0 ? (
                        linkedFacts.map((f) => (
                          <div key={f.id} className="border-l-2 border-[#142B29] pl-2.5 text-xs">
                            <p className="font-semibold text-[#132321]">{f.normalizedTerm}</p>
                            <p className="font-mono text-[11px] text-[#142B29]">{f.correctedValue ?? f.value}</p>
                          </div>
                        ))
                      ) : (
                        <p className="text-xs italic text-[#64736F]">Document header / duplicate check</p>
                      )}
                    </div>

                    <div className="hidden justify-center lg:flex lg:col-span-1">
                      <ArrowRight className="h-4 w-4 text-[#142B29]" />
                    </div>

                    <div className="lg:col-span-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9E1C1C]">
                        3. Possible Issue
                      </p>
                      <div className="mt-1 border-l-2 border-[#C62828] pl-2.5 text-xs">
                        <p className="font-semibold text-[#9E1C1C]">{alert.title}</p>
                        <p className="text-[11px] text-[#64736F]">{alert.reviewPriority} review priority</p>
                      </div>
                    </div>

                    <div className="lg:col-span-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-[#64736F]">
                        4. Human Review
                      </p>
                      <div className="mt-1 space-y-1.5 text-xs">
                        <Badge tone={alert.reviewStatus === 'open' ? 'uncertain' : 'resolved'}>
                          {getReviewStatusLabel(alert.reviewStatus)}
                        </Badge>
                        {alert.reviewedBy ? (
                          <p className="text-[11px] text-[#64736F]">{alert.reviewedBy}</p>
                        ) : (
                          <div className="flex flex-wrap gap-1">
                            <Button
                              variant="primary"
                              size="sm"
                              onClick={() => handleAlertDecision(alert.id, 'confirmed')}
                            >
                              Confirm
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => handleAlertDecision(alert.id, 'resolved')}
                            >
                              Resolve
                            </Button>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      ) : null}

      {/* Tab 4: Patient Knowledge Graph */}
      {activeTab === 'graph' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Patient Knowledge Graph — {patient.name}</CardTitle>
              <CardDescription>
                Interactive clinical entity graph connecting patient, documents, drugs, allergies, conditions, labs, and flagged paths.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <PatientKnowledgeGraph
              patient={patient}
              documents={patientDocs}
              facts={patientFacts}
              alerts={patientAlerts}
              onSelectDocument={(docId) => setSelectedDocumentId(docId)}
              onSelectFact={(factId) => setSelectedFactId(factId)}
              onSelectAlert={(alertId) => setSelectedAlertId(alertId)}
            />
          </CardContent>
        </Card>
      ) : null}

      {/* Tab 5: Hairline Clinical Audit Ledger */}
      {activeTab === 'audit' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Clinical Audit Trail</CardTitle>
              <CardDescription>
                Chronological ledger of review decisions, mock fact corrections, uploads/retries, and re-evaluations.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Select
                value={auditTypeFilter}
                onChange={(e) => setAuditTypeFilter(e.target.value)}
                aria-label="Filter audit by event type"
              >
                <option value="all">All Event Types</option>
                <option value="review_decision">Review Decisions</option>
                <option value="fact_correction">Fact Corrections</option>
                <option value="document_upload">Document Uploads</option>
                <option value="document_retry">OCR Retries</option>
                <option value="re_evaluation">Re-Evaluations</option>
                <option value="identity_resolution">Identity Resolutions</option>
                <option value="handover_preview">Handover Previews</option>
              </Select>
              <Select
                value={auditDocFilter}
                onChange={(e) => setAuditDocFilter(e.target.value)}
                aria-label="Filter audit by document"
              >
                <option value="all">All Documents</option>
                {patientDocs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title}
                  </option>
                ))}
              </Select>
            </div>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {filteredAudit.length === 0 ? (
              <div className="p-6">
                <EmptyState title="No audit events match filter" description="Adjust filters or review an alert/fact to log a new event." />
              </div>
            ) : (
              filteredAudit.map((evt) => (
                <div key={evt.id} className="px-5 py-3.5 text-xs hover:bg-[#F9FBF9]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="navy">{evt.eventType.replace('_', ' ')}</Badge>
                      <span className="font-semibold text-[#142B29]">{evt.summary}</span>
                    </div>
                    <span className="font-mono text-[11px] text-[#64736F]">{evt.timestamp}</span>
                  </div>
                  <p className="mt-1 text-[#64736F]">{evt.details}</p>
                  <p className="mt-1 font-mono text-[11px] text-[#142B29]">Actor: {evt.actor}</p>
                </div>
              ))
            )}
          </div>
        </Card>
      ) : null}

      <UncertaintyNotice
        title="Simulated Source Preview & Local Audit Boundary"
        description="Because no backend PDF store is connected, the Evidence Viewer renders clearly labelled synthetic source-page previews. Review decisions, fact corrections, and re-evaluation events update local session state only."
      />

      {/* Mock Authorised Fact Correction Dialog */}
      <Dialog
        open={correctModalOpen}
        onClose={() => setCorrectModalOpen(false)}
        title="Mock Authorised Clinical Fact Correction"
        description="Both the original extracted value and corrected value remain visible for full provenance."
      >
        {activeFact ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-3 text-xs">
              <p className="font-semibold text-[#142B29]">{activeFact.normalizedTerm}</p>
              <p className="mt-1 font-mono text-[#64736F]">
                Original Extracted Value: <strong className="text-[#132321]">{activeFact.value} {activeFact.unit ?? ''}</strong>
              </p>
              <p className="mt-0.5 text-[#64736F]">Source Excerpt: &ldquo;{activeFact.sourceExcerpt}&rdquo;</p>
            </div>

            <Input
              label="Corrected Value (Simulated)"
              value={correctedValueInput}
              onChange={(e) => setCorrectedValueInput(e.target.value)}
            />
            <Input
              label="Authorised Reviewer (Mock)"
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
            />
            <Textarea
              label="Reason for Correction"
              rows={2}
              value={correctionReason}
              onChange={(e) => setCorrectionReason(e.target.value)}
              placeholder="e.g., Confirmed with primary pharmacy that antibiotic course was substituted…"
            />

            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setCorrectModalOpen(false)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                onClick={() => {
                  if (!correctedValueInput.trim() || !correctionReason.trim()) {
                    pushToast({
                      tone: 'warning',
                      title: 'Enter corrected value and reason',
                      description: 'Audit provenance requires a non-empty correction reason.',
                    });
                    return;
                  }
                  correctFact(activeFact.id, correctedValueInput, reviewerName, correctionReason);
                  setCorrectModalOpen(false);
                  pushToast({
                    tone: 'success',
                    title: 'Fact corrected & re-evaluation triggered (Mock)',
                    description: 'Original and corrected values preserved in timeline & audit trail.',
                  });
                }}
                icon={<CheckCircle2 className="h-4 w-4" />}
              >
                Save Correction &amp; Re-Evaluate
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
