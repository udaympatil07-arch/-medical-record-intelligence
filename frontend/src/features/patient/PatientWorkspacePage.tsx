import { useMemo, useState } from 'react';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Clock,
  FileText,
  GitCompare,
  History,
  Image as ImageIcon,
  ShieldAlert,
  Sparkles,
  UserCheck,
  XCircle,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge, type BadgeTone } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Dialog } from '@/components/ui/Dialog';
import { DocumentReportPanel, getDocumentStatusMeta } from '@/components/ui/DocumentReportPanel';
import { SourceMarker } from '@/components/ui/EvidenceTrail';
import { Input, Textarea } from '@/components/ui/FormControls';
import { EmptyState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { WorkspaceStateGate } from '@/components/ui/WorkspaceStateGate';
import { Tabs, type TabOption } from '@/components/ui/Tabs';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  TableContainer,
} from '@/components/ui/Table';
import { useToast } from '@/components/ui/Toast';
import { getReviewStatusLabel } from '@/services/mediTraceAdapter';
import { cn } from '@/lib/cn';

type PatientTabId =
  | 'timeline'
  | 'what-changed'
  | 'time-machine'
  | 'facts'
  | 'imaging'
  | 'documents'
  | 'audit';

export function PatientWorkspacePage({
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
    setSelectedDocumentId,
    setSelectedFactId,
    setSelectedAlertId,
    resolveIdentityWarning,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<PatientTabId>('timeline');
  const [selectedTimeIndex, setSelectedTimeIndex] = useState<number>(999);
  const [idModalOpen, setIdModalOpen] = useState(false);
  const [reviewerName, setReviewerName] = useState('Clinician Reviewer');
  const [idNote, setIdNote] = useState('Verified patient identifiers manually.');

  const patient = snapshot.patients.find((p) => p.id === activePatientId) ?? snapshot.patients[0];
  const patientDocs = useMemo(
    () => (patient ? snapshot.documents.filter((d) => d.patientId === patient.id) : []),
    [patient, snapshot.documents]
  );
  const patientFacts = useMemo(
    () => (patient ? snapshot.facts.filter((f) => f.patientId === patient.id) : []),
    [patient, snapshot.facts]
  );
  const patientAlerts = useMemo(
    () => (patient ? snapshot.alerts.filter((a) => a.patientId === patient.id) : []),
    [patient, snapshot.alerts]
  );
  const patientEvolution = patient
    ? snapshot.evolutionChanges.filter((e) => e.patientId === patient.id)
    : [];
  const patientImaging = patient
    ? snapshot.imagingReports.filter((i) => i.patientId === patient.id)
    : [];
  const patientAudit = patient
    ? snapshot.auditEvents.filter((a) => a.patientId === patient.id)
    : [];
  const identityWarnings = patient
    ? snapshot.identityWarnings.filter((w) => w.patientId === patient.id)
    : [];
  const pendingIdWarning = identityWarnings.find((w) => w.status === 'quarantined_pending_review');

  const docMap = useMemo(() => new Map(patientDocs.map((d) => [d.id, d])), [patientDocs]);

  const sortedTimelineFacts = useMemo(
    () => [...patientFacts].sort((a, b) => a.date.localeCompare(b.date)),
    [patientFacts]
  );

  // Map fact IDs to linked alerts so timeline entries visibly connect to alerts
  const alertsByFactId = useMemo(() => {
    const map = new Map<string, typeof patientAlerts>();
    for (const alert of patientAlerts) {
      for (const fid of alert.relatedFactIds) {
        const list = map.get(fid) ?? [];
        list.push(alert);
        map.set(fid, list);
      }
    }
    return map;
  }, [patientAlerts]);

  const timeMachineDates = useMemo(() => {
    const dateSet = new Set<string>();
    patientDocs.forEach((d) => dateSet.add(d.date));
    patientFacts.forEach((f) => dateSet.add(f.date));
    return Array.from(dateSet).sort();
  }, [patientDocs, patientFacts]);

  const effectiveTimeIndex = Math.min(selectedTimeIndex, Math.max(0, timeMachineDates.length - 1));
  const cutoffDate = timeMachineDates[effectiveTimeIndex] ?? patient?.lastUpdated ?? '';

  const factsAsOfCutoff = useMemo(
    () => sortedTimelineFacts.filter((f) => f.date <= cutoffDate),
    [sortedTimelineFacts, cutoffDate]
  );

  const docsAsOfCutoff = useMemo(
    () => patientDocs.filter((d) => d.date <= cutoffDate),
    [patientDocs, cutoffDate]
  );

  if (isLoadingBackend || backendError || !patient) {
    return <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />;
  }

  const openAlerts = patientAlerts.filter((a) => a.reviewStatus === 'open');

  const tabs: TabOption<PatientTabId>[] = [
    { id: 'timeline', label: 'Clinical Timeline', count: sortedTimelineFacts.length, icon: <CalendarClock className="h-3.5 w-3.5" /> },
    { id: 'what-changed', label: 'What Changed?', count: patientEvolution.length, icon: <GitCompare className="h-3.5 w-3.5" /> },
    { id: 'time-machine', label: 'Time Machine', icon: <History className="h-3.5 w-3.5" /> },
    { id: 'facts', label: 'Structured Facts', count: patientFacts.length, icon: <Sparkles className="h-3.5 w-3.5" /> },
    { id: 'imaging', label: 'Imaging Reports', count: patientImaging.length, icon: <ImageIcon className="h-3.5 w-3.5" /> },
    { id: 'documents', label: 'Documents', count: patientDocs.length, icon: <FileText className="h-3.5 w-3.5" /> },
    { id: 'audit', label: 'Review History', count: patientAudit.length, icon: <Clock className="h-3.5 w-3.5" /> },
  ];

  const diagnosticTone = (ctx: string): BadgeTone => {
    if (ctx === 'confirmed') return 'resolved';
    if (ctx === 'suspected' || ctx === 'revised') return 'medium';
    if (ctx === 'family_history' || ctx === 'negated' || ctx === 'ruled_out') return 'uncertain';
    return 'neutral';
  };

  return (
    <div className="space-y-5">
      {/* Patient Identity Verification Warning Banner (Never Silently Merged) */}
      {pendingIdWarning ? (
        <div
          role="alert"
          className="rounded-xl border border-[#F5C2BF] bg-[#FDECEA] px-4 py-3.5"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#C62828]" />
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-sm font-bold text-[#9E1C1C]">
                    Patient Identity Verification Required — Quarantined Record Held Out of Merge
                  </h2>
                  <Badge tone="high">Never Silently Merged</Badge>
                </div>
                <p className="mt-1 text-xs text-[#7F1D1D]">
                  Document <strong>{pendingIdWarning.documentTitle}</strong> lists{' '}
                  <span className="font-mono font-semibold">{pendingIdWarning.foundName}</span> (DOB{' '}
                  <span className="font-mono font-semibold">{pendingIdWarning.foundDob}</span>, ID{' '}
                  <span className="font-mono">{pendingIdWarning.foundIdNumber}</span>) vs active chart{' '}
                  <span className="font-mono font-semibold">{pendingIdWarning.expectedName}</span> (DOB{' '}
                  <span className="font-mono font-semibold">{pendingIdWarning.expectedDob}</span>).
                </p>
              </div>
            </div>
            <Button variant="danger" size="sm" onClick={() => setIdModalOpen(true)}>
              Authorised Review &amp; Resolution
            </Button>
          </div>
        </div>
      ) : identityWarnings.length > 0 ? (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-[#BBE0BE] bg-[#E8F5E9] px-4 py-2.5 text-xs text-[#1E5622]">
          <span className="flex items-center gap-2 font-medium">
            <CheckCircle2 className="h-4 w-4" />
            Identity warning resolved ({identityWarnings[0].status.replace(/_/g, ' ')}) by{' '}
            {identityWarnings[0].resolvedBy}.
          </span>
        </div>
      ) : null}

      {/* Unified Patient Chart Header */}
      <Card className="border-[#C4CFC9]">
        <CardContent className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2.5">
                <h1 className="text-2xl font-bold tracking-tight text-[#142B29]">{patient.name}</h1>
                <Badge tone="navy" icon={<UserCheck className="h-3.5 w-3.5" />}>
                  {patient.mrn}
                </Badge>
                <Badge tone="teal">Synthetic Chart</Badge>
              </div>
              <p className="font-mono text-xs text-[#64736F]">
                DOB {patient.dob} ({patient.age}y {patient.sex}) · Blood {patient.bloodGroup} · {patient.primaryFacility}
              </p>
              <p className="max-w-3xl pt-1 text-sm text-[#132321]">{patient.summaryHeadline}</p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline-teal"
                size="sm"
                onClick={() => onNavigate('radar')}
                icon={<AlertTriangle className="h-3.5 w-3.5" />}
              >
                Error Radar ({openAlerts.length} open)
              </Button>
              <Button variant="secondary" size="sm" onClick={() => onNavigate('evidence')}>
                Evidence &amp; Graph
              </Button>
              <Button variant="primary" size="sm" onClick={() => onNavigate('collaboration')}>
                Smart Handover
              </Button>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-[#E6ECE8] pt-3.5 text-xs">
            <div className="flex items-center gap-2.5">
              <span className="font-medium text-[#64736F]">Record Completeness</span>
              <div className="h-2 w-28 overflow-hidden rounded-full bg-[#E2E8E4]">
                <div
                  className="h-full rounded-full bg-[#142B29]"
                  style={{ width: `${patient.completenessScore}%` }}
                />
              </div>
              <span className="font-mono font-semibold text-[#142B29] tabular-nums">
                {patient.completenessScore}%
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-medium text-[#64736F]">Gaps:</span>
              {patient.missingDomains.map((gap) => (
                <Badge key={gap} tone="uncertain" showDefaultIcon>
                  {gap}
                </Badge>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {/* Tab 1: Connected Clinical Timeline (No Nested Card Clutter) */}
      {activeTab === 'timeline' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-8">
            <CardHeader>
              <div>
                <CardTitle>Chronological Clinical Timeline Reconstruction</CardTitle>
                <CardDescription>
                  Multi-facility events aligned along a single trace spine. Click any source marker to inspect its highlighted page passage.
                </CardDescription>
              </div>
            </CardHeader>
            <div className="divide-y divide-[#E6ECE8]">
              {sortedTimelineFacts.map((fact) => {
                const doc = docMap.get(fact.documentId);
                const linkedAlerts = alertsByFactId.get(fact.id) ?? [];
                const hasOpenAlert = linkedAlerts.some((a) => a.reviewStatus === 'open');

                return (
                  <div
                    key={fact.id}
                    className={cn(
                      'relative flex flex-col gap-2 px-5 py-4 transition-colors hover:bg-[#F9FBF9] sm:flex-row sm:gap-5',
                      hasOpenAlert && 'bg-[#FDECEA]/25'
                    )}
                  >
                    {/* Date & Trace Node Column */}
                    <div className="flex shrink-0 items-center gap-2.5 sm:w-28 sm:flex-col sm:items-start sm:gap-1">
                      <div className="flex items-center gap-2">
                        <span
                          aria-hidden="true"
                          className={cn(
                            'h-2.5 w-2.5 rounded-full border-2 border-white shadow-xs',
                            hasOpenAlert ? 'bg-[#C62828]' : 'bg-[#142B29]'
                          )}
                        />
                        <span className="font-mono text-xs font-semibold text-[#142B29]">
                          {fact.date}
                        </span>
                      </div>
                      <span className="font-mono text-[11px] text-[#64736F] sm:pl-4">
                        Conf {Math.round(fact.confidenceScore * 100)}%
                      </span>
                    </div>

                    {/* Fact Content */}
                    <div className="min-w-0 flex-1 space-y-1.5 border-l border-[#D9E1DC] pl-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <h3 className="text-sm font-semibold text-[#142B29]">
                            {fact.normalizedTerm}
                          </h3>
                          <Badge tone="navy">{fact.category}</Badge>
                          <Badge tone={diagnosticTone(fact.diagnosticContext)}>
                            {fact.diagnosticContext.replace('_', ' ')}
                          </Badge>
                          <Badge tone="neutral">{fact.temporalContext}</Badge>
                          {fact.extractionStatus === 'corrected' ? (
                            <Badge tone="resolved">Corrected (Mock)</Badge>
                          ) : fact.extractionStatus === 'uncertain' ? (
                            <Badge tone="uncertain" showDefaultIcon>
                              Uncertain
                            </Badge>
                          ) : null}
                        </div>

                        <SourceMarker
                          docTitle={doc?.title ?? fact.documentId}
                          pageNumber={fact.pageNumber}
                          highlighted={hasOpenAlert}
                          onClick={() => {
                            setSelectedDocumentId(fact.documentId);
                            setSelectedFactId(fact.id);
                            if (linkedAlerts[0]) setSelectedAlertId(linkedAlerts[0].id);
                            onNavigate('evidence');
                          }}
                        />
                      </div>

                      <p className="font-mono text-xs text-[#132321]">
                        {fact.correctedValue ? (
                          <>
                            <span className="line-through text-[#64736F]">
                              {fact.value} {fact.unit ?? ''}
                            </span>{' '}
                            <span className="font-semibold text-[#2E7D32]">
                              → {fact.correctedValue} (Corrected)
                            </span>
                          </>
                        ) : (
                          <>
                            {fact.value} {fact.unit ?? ''}
                            {fact.normalizedValue
                              ? `  →  Normalised: ${fact.normalizedValue} ${fact.normalizedUnit}`
                              : ''}
                          </>
                        )}
                      </p>

                      <p className="text-xs text-[#64736F]">
                        Source wording: &ldquo;{fact.rawWording}&rdquo; · {fact.confidenceRationale}
                      </p>

                      {linkedAlerts.length > 0 ? (
                        <div className="flex flex-wrap items-center gap-2 pt-0.5">
                          {linkedAlerts.map((al) => (
                            <button
                              key={al.id}
                              type="button"
                              onClick={() => {
                                setSelectedAlertId(al.id);
                                setSelectedDocumentId(fact.documentId);
                                setSelectedFactId(fact.id);
                                onNavigate('radar');
                              }}
                              className={cn(
                                'inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium cursor-pointer transition-colors',
                                al.reviewStatus === 'open'
                                  ? 'border-[#F5C2BF] bg-[#FDECEA] text-[#9E1C1C] hover:bg-[#FADBD8]'
                                  : 'border-[#BBE0BE] bg-[#E8F5E9] text-[#1E5622]'
                              )}
                            >
                              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                              <span>
                                {al.reviewPriority.toUpperCase()} priority: {al.title} ({getReviewStatusLabel(al.reviewStatus)}) →
                              </span>
                            </button>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {/* Connected Alerts Rail */}
          <Card className="lg:col-span-4 h-fit">
            <CardHeader>
              <div>
                <CardTitle>Connected Alerts ({patientAlerts.length})</CardTitle>
                <CardDescription>Click an item to open in Error Radar or inspect evidence</CardDescription>
              </div>
            </CardHeader>
            <div className="divide-y divide-[#E6ECE8]">
              {patientAlerts.map((alert) => {
                const ref = alert.evidenceRefs[0];
                return (
                  <div key={alert.id} className="p-4 space-y-2 hover:bg-[#F9FBF9]">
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
                        {alert.reviewPriority} review priority
                      </Badge>
                      <Badge tone={alert.reviewStatus === 'open' ? 'uncertain' : 'resolved'}>
                        {getReviewStatusLabel(alert.reviewStatus)}
                      </Badge>
                    </div>
                    <p className="text-xs font-semibold text-[#142B29]">{alert.title}</p>
                    <p className="text-xs text-[#64736F] leading-5">{alert.summary}</p>
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      {ref ? (
                        <SourceMarker
                          docTitle={ref.documentTitle}
                          pageNumber={ref.pageNumber}
                          onClick={() => {
                            setSelectedAlertId(alert.id);
                            setSelectedDocumentId(ref.documentId);
                            onNavigate('evidence');
                          }}
                        />
                      ) : null}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setSelectedAlertId(alert.id);
                          if (ref) setSelectedDocumentId(ref.documentId);
                          onNavigate('radar');
                        }}
                      >
                        Review →
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
        </div>
      ) : null}

      {/* Tab 2: Medical History Evolution & "What changed?" */}
      {activeTab === 'what-changed' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Medical History Evolution — &ldquo;What Changed?&rdquo;</CardTitle>
              <CardDescription>
                Chronological record diffs showing additions, superseded drafts, discontinued therapies, and flagged discrepancies.
              </CardDescription>
            </div>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {patientEvolution.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  title="No historical diff entries yet"
                  description="Upload additional dated documents to observe record evolution."
                />
              </div>
            ) : (
              patientEvolution.map((item) => {
                const doc = docMap.get(item.documentId);
                return (
                  <div key={item.id} className="p-5 space-y-2.5 hover:bg-[#F9FBF9]">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-[#142B29]">{item.date}</span>
                        <Badge
                          tone={
                            item.changeType === 'flagged'
                              ? 'high'
                              : item.changeType === 'superseded' || item.changeType === 'discontinued'
                              ? 'medium'
                              : 'teal'
                          }
                        >
                          {item.changeType.toUpperCase()}
                        </Badge>
                        <h3 className="text-sm font-semibold text-[#142B29]">{item.title}</h3>
                      </div>
                      <SourceMarker
                        docTitle={doc?.title ?? item.documentId}
                        pageNumber={item.pageNumber}
                        onClick={() => {
                          setSelectedDocumentId(item.documentId);
                          onNavigate('evidence');
                        }}
                      />
                    </div>
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {item.beforeText ? (
                        <div className="border-l-2 border-[#C4CFC9] pl-3 text-xs">
                          <p className="font-semibold uppercase tracking-wide text-[#64736F] text-[10px]">
                            Prior State
                          </p>
                          <p className="mt-0.5 text-[#64736F]">{item.beforeText}</p>
                        </div>
                      ) : null}
                      <div className={cn('border-l-2 border-[#142B29] pl-3 text-xs', !item.beforeText && 'md:col-span-2')}>
                        <p className="font-semibold uppercase tracking-wide text-[#142B29] text-[10px]">
                          Updated State
                        </p>
                        <p className="mt-0.5 font-medium text-[#132321]">{item.afterText}</p>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Card>
      ) : null}

      {/* Tab 3: Patient History Time Machine */}
      {activeTab === 'time-machine' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Patient History Time Machine</CardTitle>
              <CardDescription>
                Inspect exactly which source documents and extracted facts existed on or before a chosen date.
              </CardDescription>
            </div>
            <Badge tone="navy" className="font-mono">
              Snapshot As Of: {cutoffDate}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label htmlFor="time-machine-range" className="text-xs font-semibold text-[#142B29]">
                  Scrub Record Snapshot Date
                </label>
                <span className="font-mono text-xs text-[#142B29]">
                  Step {effectiveTimeIndex + 1} of {timeMachineDates.length} ({cutoffDate})
                </span>
              </div>
              <input
                id="time-machine-range"
                type="range"
                min={0}
                max={Math.max(0, timeMachineDates.length - 1)}
                value={effectiveTimeIndex}
                onChange={(e) => setSelectedTimeIndex(Number(e.target.value))}
                className="mt-3 w-full accent-[#142B29] cursor-pointer"
              />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {timeMachineDates.map((d, idx) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => setSelectedTimeIndex(idx)}
                    className={cn(
                      'rounded border px-2 py-1 font-mono text-[11px] cursor-pointer transition-colors',
                      idx === effectiveTimeIndex
                        ? 'border-[#142B29] bg-[#142B29] text-white'
                        : 'border-[#D9E1DC] bg-white text-[#64736F] hover:text-[#142B29]'
                    )}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#64736F]">
                  Documents Known As Of {cutoffDate} ({docsAsOfCutoff.length})
                </h3>
                <ul className="mt-2 divide-y divide-[#E6ECE8] border-y border-[#E6ECE8]">
                  {docsAsOfCutoff.map((d) => (
                    <li key={d.id} className="flex items-center justify-between gap-2 py-2.5 text-xs">
                      <span className="font-medium text-[#132321]">{d.title}</span>
                      <span className="font-mono text-[#64736F]">{d.date}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#64736F]">
                  Facts Extracted As Of {cutoffDate} ({factsAsOfCutoff.length})
                </h3>
                <ul className="mt-2 divide-y divide-[#E6ECE8] border-y border-[#E6ECE8]">
                  {factsAsOfCutoff.map((f) => (
                    <li key={f.id} className="py-2.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#142B29]">{f.normalizedTerm}</span>
                        <span className="font-mono text-[11px] text-[#64736F]">{f.date}</span>
                      </div>
                      <p className="mt-0.5 font-mono text-[11px] text-[#132321]">
                        {f.value} {f.unit ?? ''} · {f.diagnosticContext.replace('_', ' ')}
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {/* Tab 4: Structured Facts Table */}
      {activeTab === 'facts' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Structured Clinical Facts with Provenance &amp; Context</CardTitle>
              <CardDescription>
                Original source wording preserved alongside normalised terms, units, temporal/diagnostic context, and confidence rationale.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <TableContainer>
              <Table>
                <TableHead>
                  <tr>
                    <TableHeaderCell>Date</TableHeaderCell>
                    <TableHeaderCell>Category</TableHeaderCell>
                    <TableHeaderCell>Normalised &amp; Original Wording</TableHeaderCell>
                    <TableHeaderCell>Value / Units</TableHeaderCell>
                    <TableHeaderCell>Context &amp; Confidence</TableHeaderCell>
                    <TableHeaderCell>Source</TableHeaderCell>
                  </tr>
                </TableHead>
                <TableBody>
                  {patientFacts.map((fact) => {
                    const doc = docMap.get(fact.documentId);
                    return (
                      <TableRow key={fact.id}>
                        <TableCell className="font-mono text-xs whitespace-nowrap">{fact.date}</TableCell>
                        <TableCell>
                          <Badge tone="navy">{fact.category}</Badge>
                        </TableCell>
                        <TableCell className="max-w-xs">
                          <p className="text-xs font-semibold text-[#142B29]">{fact.normalizedTerm}</p>
                          <p className="mt-0.5 text-[11px] text-[#64736F]">
                            Raw: &ldquo;{fact.rawWording}&rdquo;
                          </p>
                          <p className="font-mono text-[10px] text-[#64736F]">{fact.codeSystem}</p>
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          <p className="font-medium">
                            {fact.correctedValue ?? fact.value} {fact.unit ?? ''}
                          </p>
                          {fact.normalizedValue ? (
                            <p className="text-[11px] text-[#142B29]">
                              = {fact.normalizedValue} {fact.normalizedUnit}
                            </p>
                          ) : null}
                        </TableCell>
                        <TableCell className="space-y-1">
                          <div className="flex flex-wrap gap-1">
                            <Badge tone={diagnosticTone(fact.diagnosticContext)}>
                              {fact.diagnosticContext.replace('_', ' ')}
                            </Badge>
                            <Badge tone="neutral">{fact.temporalContext}</Badge>
                          </div>
                          <p className="font-mono text-[11px] text-[#64736F]">
                            {Math.round(fact.confidenceScore * 100)}% · {fact.extractionStatus}
                          </p>
                        </TableCell>
                        <TableCell className="whitespace-nowrap">
                          <SourceMarker
                            docTitle={doc?.title ?? fact.documentId}
                            pageNumber={fact.pageNumber}
                            onClick={() => {
                              setSelectedDocumentId(fact.documentId);
                              setSelectedFactId(fact.id);
                              onNavigate('evidence');
                            }}
                          />
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </TableContainer>
          </CardContent>
        </Card>
      ) : null}

      {/* Tab 5: Imaging Reports */}
      {activeTab === 'imaging' ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {patientImaging.length === 0 ? (
            <EmptyState
              title="No written imaging reports indexed for this patient"
              description="Upload an X-Ray, CT, or MRI report to extract findings, impressions, and follow-up recommendations."
              className="lg:col-span-2"
            />
          ) : (
            patientImaging.map((img) => {
              const doc = docMap.get(img.documentId);
              return (
                <Card key={img.id}>
                  <CardHeader>
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge tone="teal">{img.modality}</Badge>
                        <CardTitle>{img.studyTitle}</CardTitle>
                      </div>
                      <CardDescription className="mt-1">
                        Study Date: {img.studyDate} · {doc?.facility} · Page {img.pageNumber}
                      </CardDescription>
                    </div>
                    {img.followUpStatus === 'no_result_found_in_records_reviewed' ? (
                      <Badge tone="high" showDefaultIcon>
                        Follow-Up Unmatched
                      </Badge>
                    ) : (
                      <Badge tone="resolved">No Open Follow-Up</Badge>
                    )}
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64736F]">
                        Extracted Findings
                      </p>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[#132321]">
                        {img.findings.map((line) => (
                          <li key={line}>{line}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="border-l-2 border-[#142B29] pl-3 text-xs">
                      <p className="font-semibold text-[#142B29]">Radiology Impression</p>
                      <p className="mt-0.5 text-[#132321]">{img.impression}</p>
                    </div>
                    {img.recommendedFollowUp ? (
                      <div className="rounded-lg border border-[#F3D7A4] bg-[#FFF4E0] p-3">
                        <p className="text-xs font-semibold text-[#7D4A00]">
                          Recommended Follow-Up (No result found in the records reviewed)
                        </p>
                        <p className="mt-1 text-xs text-[#7D4A00]">{img.recommendedFollowUp}</p>
                      </div>
                    ) : null}
                    <div className="flex justify-end">
                      <SourceMarker
                        docTitle={doc?.title ?? img.documentId}
                        pageNumber={img.pageNumber}
                        onClick={() => {
                          setSelectedDocumentId(img.documentId);
                          onNavigate('evidence');
                        }}
                      />
                    </div>
                  </CardContent>
                </Card>
              );
            })
          )}
        </div>
      ) : null}

      {/* Tab 6: Patient Documents */}
      {activeTab === 'documents' ? (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Documents Linked to {patient.name}</CardTitle>
                <CardDescription>
                  Uploaded clinical documents, OCR quality scores, extracted raw text, and report status
                </CardDescription>
              </div>
              <Button variant="primary" size="sm" onClick={() => onNavigate('upload')}>
                Upload New Document
              </Button>
            </CardHeader>
            <div className="divide-y divide-[#E6ECE8]">
              {patientDocs.map((d) => {
                const docFactCount = patientFacts.filter((f) => f.documentId === d.id).length;
                const statusMeta = getDocumentStatusMeta(d.processingStatus, docFactCount);
                return (
                  <div
                    key={d.id}
                    className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-[#F9FBF9]"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-[#142B29]">{d.title}</span>
                        <Badge tone={statusMeta.tone} showDefaultIcon>
                          {statusMeta.label}
                        </Badge>
                        {d.extractorUsed ? <Badge tone="neutral">{d.extractorUsed}</Badge> : null}
                      </div>
                      <p className="font-mono text-xs text-[#64736F]">
                        {d.date} · {d.documentType} · Text quality {Math.round(d.ocrConfidence * 100)}%
                      </p>
                      {d.failureReason ? (
                        <p className="text-xs text-[#7D4A00]">{d.failureReason}</p>
                      ) : null}
                    </div>
                    <Button
                      variant="outline-teal"
                      size="sm"
                      onClick={() => {
                        setSelectedDocumentId(d.id);
                        onNavigate('evidence');
                      }}
                    >
                      Open in Evidence Viewer
                    </Button>
                  </div>
                );
              })}
            </div>
          </Card>

          {patientDocs.map((d) => (
            <DocumentReportPanel
              key={d.id}
              document={d}
              facts={patientFacts.filter((f) => f.documentId === d.id)}
              alerts={patientAlerts.filter((a) =>
                a.evidenceRefs.some((ev) => ev.documentId === d.id)
              )}
              onNavigate={onNavigate}
              onSelectForEvidence={setSelectedDocumentId}
            />
          ))}
        </div>
      ) : null}

      {/* Tab 7: Patient Review & Audit History */}
      {activeTab === 'audit' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Patient Clinical Audit Trail</CardTitle>
              <CardDescription>Chronological ledger of reviews, corrections, and identity resolutions</CardDescription>
            </div>
            <Button variant="secondary" size="sm" onClick={() => onNavigate('evidence')}>
              Full Audit Explorer
            </Button>
          </CardHeader>
          <div className="divide-y divide-[#E6ECE8]">
            {patientAudit.length === 0 ? (
              <div className="p-6">
                <EmptyState title="No audit events yet" description="Review an alert or correct a fact to generate audit events." />
              </div>
            ) : (
              patientAudit.map((evt) => (
                <div key={evt.id} className="px-5 py-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#142B29]">{evt.summary}</span>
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
        title="Clinical Oversight Notice"
        description="Extracted timelines, suspected conditions, and completeness scores organise source text for human review. Qualified clinicians retain full responsibility for verification."
      />

      {/* Mock Authorised Identity Verification & Resolution Dialog */}
      <Dialog
        open={idModalOpen}
        onClose={() => setIdModalOpen(false)}
        title="Authorised Patient Identity Resolution (Mock)"
        description="MediTrace quarantines records with demographic mismatches instead of silently merging them."
      >
        {pendingIdWarning ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-3">
                <p className="text-[11px] font-semibold uppercase text-[#64736F]">Active Patient Chart</p>
                <p className="mt-1 text-sm font-bold text-[#142B29]">{pendingIdWarning.expectedName}</p>
                <p className="font-mono text-xs text-[#132321]">DOB: {pendingIdWarning.expectedDob}</p>
                <p className="font-mono text-xs text-[#64736F]">MRN: {pendingIdWarning.expectedIdNumber}</p>
              </div>
              <div className="rounded-lg border border-[#F5C2BF] bg-[#FDECEA] p-3">
                <p className="text-[11px] font-semibold uppercase text-[#9E1C1C]">Quarantined Document Header</p>
                <p className="mt-1 text-sm font-bold text-[#9E1C1C]">{pendingIdWarning.foundName}</p>
                <p className="font-mono text-xs text-[#7F1D1D]">DOB: {pendingIdWarning.foundDob}</p>
                <p className="font-mono text-xs text-[#7F1D1D]">ID: {pendingIdWarning.foundIdNumber}</p>
              </div>
            </div>

            <Input
              label="Authorised Reviewer Name (Mock)"
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
            />
            <Textarea
              label="Verification Basis / Audit Note"
              rows={2}
              value={idNote}
              onChange={(e) => setIdNote(e.target.value)}
            />

            <div className="flex flex-wrap justify-end gap-2 pt-2">
              <Button
                variant="danger"
                onClick={() => {
                  resolveIdentityWarning(pendingIdWarning.id, 'rejected_wrong_patient', reviewerName, idNote);
                  setIdModalOpen(false);
                  pushToast({
                    tone: 'warning',
                    title: 'Document rejected from patient chart (Mock)',
                    description: 'Audit trail updated; quarantined document remains excluded.',
                  });
                }}
                icon={<XCircle className="h-4 w-4" />}
              >
                Reject — Different Patient
              </Button>
              <Button
                variant="primary"
                onClick={() => {
                  resolveIdentityWarning(pendingIdWarning.id, 'verified_same_patient', reviewerName, idNote);
                  setIdModalOpen(false);
                  pushToast({
                    tone: 'success',
                    title: 'Identity verified & linked (Mock)',
                    description: 'Authorised confirmation recorded in clinical audit trail.',
                  });
                }}
                icon={<CheckCircle2 className="h-4 w-4" />}
              >
                Confirm Same Patient &amp; Merge
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
