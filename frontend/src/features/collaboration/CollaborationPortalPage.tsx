import { useMemo, useState } from 'react';
import {
  ArrowRightLeft,
  CheckCircle2,
  ClipboardCopy,
  KeyRound,
  Lock,
  Share2,
  ShieldCheck,
  UserCircle2,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { SourceMarker } from '@/components/ui/EvidenceTrail';
import { Checkbox, Input, Select } from '@/components/ui/FormControls';
import { UncertaintyNotice } from '@/components/ui/StatePanels';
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

type CollabTab = 'handover' | 'transfer' | 'portal';

export function CollaborationPortalPage({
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
    toggleConsentRule,
    recordHandoverPreviewAudit,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<CollabTab>('handover');
  const [excludedFactIds, setExcludedFactIds] = useState<string[]>([]);
  const [recipientFacility, setRecipientFacility] = useState('');
  const [transferReason, setTransferReason] = useState('');
  const [transferMode, setTransferMode] = useState<'emergency' | 'elective'>('emergency');

  const patient = snapshot.patients.find((p) => p.id === activePatientId) ?? snapshot.patients[0];
  const patientFacts = useMemo(
    () => (patient ? snapshot.facts.filter((f) => f.patientId === patient.id) : []),
    [patient, snapshot.facts]
  );
  const patientDocs = useMemo(
    () => (patient ? snapshot.documents.filter((d) => d.patientId === patient.id) : []),
    [patient, snapshot.documents]
  );
  const patientAlerts = patient
    ? snapshot.alerts.filter((a) => a.patientId === patient.id && a.reviewStatus === 'open')
    : [];
  const docMap = useMemo(() => new Map(patientDocs.map((d) => [d.id, d])), [patientDocs]);

  const includedFacts = patientFacts.filter((f) => !excludedFactIds.includes(f.id));

  const toggleFactIncluded = (factId: string) => {
    setExcludedFactIds((prev) =>
      prev.includes(factId) ? prev.filter((id) => id !== factId) : [...prev, factId]
    );
  };

  const handoverText = useMemo(() => {
    if (!patient) return '';
    const lines = [
      `MEDICAL RECORD INTELLIGENCE — SOURCE-LINKED CLINICAL HANDOVER PREVIEW`,
      `Patient: ${patient.name} | MRN: ${patient.mrn} | DOB: ${patient.dob}`,
      `Recipient: ${recipientFacility || 'Not specified'}`,
      `---`,
      `Included Facts (${includedFacts.length}):`,
      ...includedFacts.map((f) => {
        const doc = docMap.get(f.documentId);
        return `• [${f.category.toUpperCase()}] ${f.normalizedTerm}: ${f.correctedValue ?? f.value} ${f.unit ?? ''} (${f.date}) [Source: ${doc?.title ?? f.documentId}, p.${f.pageNumber}]`;
      }),
      `---`,
      `Open Reconciliation Items (${patientAlerts.length}):`,
      ...patientAlerts.map((a) => `• [${a.reviewPriority.toUpperCase()} REVIEW PRIORITY] ${a.title}`),
    ];
    return lines.join('\n');
  }, [patient, recipientFacility, includedFacts, docMap, patientAlerts]);

  if (isLoadingBackend || backendError || !patient) {
    return <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />;
  }

  const tabs: TabOption<CollabTab>[] = [
    { id: 'handover', label: 'Smart Clinical Handover', count: includedFacts.length, icon: <Share2 className="h-3.5 w-3.5" /> },
    { id: 'transfer', label: 'Hospital Transfer & Sharing Preview', icon: <ArrowRightLeft className="h-3.5 w-3.5" /> },
    { id: 'portal', label: 'Patient Portal, Consent & Access', icon: <UserCircle2 className="h-3.5 w-3.5" /> },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Collaboration &amp; Patient Access · Preview — Backend Integration Required
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Hospital Collaboration, Handover &amp; Patient Portal
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Curate source-linked handovers for {patient.name}, preview hospital transfer packets, and inspect patient consent &amp; access-control boundaries.
          </p>
        </div>
        <Badge tone="uncertain">Integration Required</Badge>
      </div>

      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {/* Tab 1: Smart Clinical Handover */}
      {activeTab === 'handover' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader>
              <div>
                <CardTitle>Select Facts for Source-Linked Handover</CardTitle>
                <CardDescription>
                  Include or remove facts and inspect each item&apos;s document/page provenance before previewing.
                </CardDescription>
              </div>
              <Badge tone="teal">{includedFacts.length} / {patientFacts.length} included</Badge>
            </CardHeader>
            <div className="divide-y divide-[#E6ECE8]">
              {patientFacts.map((fact) => {
                const doc = docMap.get(fact.documentId);
                const checked = !excludedFactIds.includes(fact.id);
                return (
                  <div
                    key={fact.id}
                    className="flex flex-wrap items-start justify-between gap-3 px-5 py-3 hover:bg-[#F9FBF9]"
                  >
                    <Checkbox
                      checked={checked}
                      onChange={() => toggleFactIncluded(fact.id)}
                      label={`${fact.normalizedTerm} (${fact.correctedValue ?? fact.value} ${fact.unit ?? ''})`}
                      description={`${fact.date} · ${fact.diagnosticContext.replace('_', ' ')}`}
                    />
                    <SourceMarker
                      docTitle={doc?.title ?? fact.documentId}
                      pageNumber={fact.pageNumber}
                      onClick={() => {
                        setSelectedDocumentId(fact.documentId);
                        setSelectedFactId(fact.id);
                        onNavigate('evidence');
                      }}
                    />
                  </div>
                );
              })}
            </div>
          </Card>

          <Card className="lg:col-span-5">
            <CardHeader>
              <div>
                <CardTitle>Generated Handover Packet Preview</CardTitle>
                <CardDescription>Every bullet retains source document and page citation</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <Input
                label="Receiving Clinical Team (Preview)"
                value={recipientFacility}
                onChange={(e) => setRecipientFacility(e.target.value)}
              />
              <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-3 font-mono text-[11px] leading-5 text-[#132321]">
                {handoverText}
              </pre>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    recordHandoverPreviewAudit(patient.id, recipientFacility, includedFacts.length);
                    if (navigator.clipboard) {
                      navigator.clipboard.writeText(handoverText).catch(() => undefined);
                    }
                    pushToast({
                      tone: 'success',
                      title: 'Handover preview logged & copied (Simulated)',
                      description: `Recorded local preview for ${includedFacts.length} facts in Audit Trail.`,
                    });
                  }}
                  icon={<ClipboardCopy className="h-3.5 w-3.5" />}
                >
                  Copy &amp; Log Handover Preview
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Tab 2: Hospital Transfer Mode & Authorised Sharing Preview */}
      {activeTab === 'transfer' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader>
              <div>
                <CardTitle>Hospital Transfer Mode &amp; Authorised Sharing Preview</CardTitle>
                <CardDescription>
                  Simulated cross-facility packet preparation. Live sharing requires backend authentication, consent enforcement, and transport encryption.
                </CardDescription>
              </div>
              <Badge tone="medium">Integration Required</Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Select
                  label="Transfer Urgency Mode (Preview)"
                  value={transferMode}
                  onChange={(e) => setTransferMode(e.target.value as 'emergency' | 'elective')}
                >
                  <option value="emergency">Acute / ED Transfer Mode</option>
                  <option value="elective">Specialist / Outpatient Referral</option>
                </Select>
                <Input
                  label="Destination Facility (Fictional)"
                  value={recipientFacility}
                  onChange={(e) => setRecipientFacility(e.target.value)}
                />
              </div>
              <Input
                label="Transfer Context Note"
                value={transferReason}
                onChange={(e) => setTransferReason(e.target.value)}
              />

              <div className="rounded-xl border border-[#D9E1DC] bg-[#F4F7F4] p-4 space-y-2.5">
                <p className="text-xs font-semibold text-[#142B29]">Transfer Packet Safety Checklist</p>
                <div className="space-y-1.5 text-xs text-[#132321]">
                  <p className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-[#2E7D32]" />
                    Source-linked allergies, anticoagulation &amp; recent creatinine units included
                  </p>
                  <p className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-[#2E7D32]" />
                    Unresolved review alerts ({patientAlerts.length}) flagged visibly for receiving team
                  </p>
                  <p className="flex items-center gap-2">
                    <Lock className="h-4 w-4 text-[#64736F]" />
                    Quarantined identity mismatch records excluded automatically until verified
                  </p>
                </div>
              </div>

              <Button
                variant="outline-teal"
                size="sm"
                onClick={() => {
                  recordHandoverPreviewAudit(patient.id, `Transfer Preview: ${recipientFacility}`, includedFacts.length);
                  pushToast({
                    tone: 'info',
                    title: 'Transfer packet preview prepared (Simulated)',
                    description: 'No external transmission occurred — backend sharing API required for live transfer.',
                  });
                }}
              >
                Generate Simulated Transfer Token Preview
              </Button>
            </CardContent>
          </Card>

          <Card className="lg:col-span-5">
            <CardHeader>
              <div>
                <CardTitle>Backend Requirements for Live Sharing</CardTitle>
                <CardDescription>Honest boundary between prototype UI and teammate services</CardDescription>
              </div>
              <KeyRound className="h-4 w-4 text-[#142B29]" />
            </CardHeader>
            <CardContent className="space-y-3 text-xs text-[#64736F]">
              <div className="rounded-lg border border-dashed border-[#B5C2BC] bg-[#EEF2F4] p-3">
                <p className="font-semibold text-[#142B29]">Required Backend Modules</p>
                <ul className="mt-1.5 list-disc space-y-1 pl-4">
                  <li>OAuth2 / OIDC clinician &amp; patient authentication</li>
                  <li>Cryptographic short-lived sharing tokens &amp; revocation</li>
                  <li>Server-side consent policy enforcement before payload assembly</li>
                  <li>Encrypted PostgreSQL / object storage &amp; immutable audit logging</li>
                </ul>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Tab 3: Patient Portal, Consent Management & Access Control */}
      {activeTab === 'portal' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-6">
            <CardHeader>
              <div>
                <CardTitle>Patient Portal View Preview — {patient.name}</CardTitle>
                <CardDescription>
                  Clear, non-diagnostic summary helping patients review their own record timeline and spot discrepancies.
                </CardDescription>
              </div>
              <Badge tone="teal">Patient-Facing Preview</Badge>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-3.5">
                <p className="font-semibold text-[#142B29]">Your Record Summary (Synthetic Demo)</p>
                <p className="mt-1 leading-5 text-[#132321]">{patient.summaryHeadline}</p>
              </div>
              <div className="rounded-lg border border-[#D9E1DC] bg-white p-3.5">
                <p className="font-semibold text-[#142B29]">Items to Discuss With Your Care Team</p>
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[#64736F]">
                  {patientAlerts.map((a) => (
                    <li key={a.id}>{a.title}</li>
                  ))}
                  {patient.missingDomains.map((g) => (
                    <li key={g}>Possible missing record: {g}</li>
                  ))}
                </ul>
              </div>
            </CardContent>
          </Card>

          <Card className="lg:col-span-6">
            <CardHeader>
              <div>
                <CardTitle>Consent Management &amp; Access Control (Preview)</CardTitle>
                <CardDescription>Toggle local demo consent scopes; real enforcement requires backend auth</CardDescription>
              </div>
              <ShieldCheck className="h-4 w-4 text-[#142B29]" />
            </CardHeader>
            <CardContent className="space-y-4">
              {snapshot.consentRules.length === 0 ? (
                <p className="rounded-lg border border-dashed border-[#D9E1DC] bg-[#F9FBF9] p-3 text-xs text-[#64736F]">
                  No consent policies configured. Server-side consent &amp; OAuth2 enforcement must be connected to persist access policies.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {snapshot.consentRules.map((rule) => (
                    <div
                      key={rule.id}
                      className="flex items-start justify-between gap-3 rounded-lg border border-[#D9E1DC] bg-[#F9FBF9] p-3"
                    >
                      <Checkbox
                        checked={rule.granted}
                        onChange={() => {
                          toggleConsentRule(rule.id);
                          pushToast({
                            tone: 'info',
                            title: 'Consent preference toggled (Local Preview)',
                            description: `${rule.recipientRole} updated in browser state only.`,
                          });
                        }}
                        label={rule.recipientRole}
                        description={`${rule.scope} • ${rule.expiryLabel}`}
                      />
                      <Badge tone={rule.granted ? 'resolved' : 'uncertain'}>
                        {rule.granted ? 'Allowed' : 'Restricted'}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}

              <TableContainer>
                <Table>
                  <TableHead>
                    <tr>
                      <TableHeaderCell>Role (RBAC Preview)</TableHeaderCell>
                      <TableHeaderCell>Permitted Actions</TableHeaderCell>
                    </tr>
                  </TableHead>
                  <TableBody>
                    <TableRow>
                      <TableCell className="text-xs font-semibold text-[#142B29]">Clinician Reviewer</TableCell>
                      <TableCell className="text-xs text-[#64736F]">View evidence, review alerts, correct facts, export handover</TableCell>
                    </TableRow>
                    <TableRow>
                      <TableCell className="text-xs font-semibold text-[#142B29]">Patient Portal User</TableCell>
                      <TableCell className="text-xs text-[#64736F]">View plain-language timeline, manage sharing consent, flag errors</TableCell>
                    </TableRow>
                    <TableRow>
                      <TableCell className="text-xs font-semibold text-[#142B29]">Compliance Auditor</TableCell>
                      <TableCell className="text-xs text-[#64736F]">Read-only audit log &amp; provenance inspection</TableCell>
                    </TableRow>
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </div>
      ) : null}

      <UncertaintyNotice
        title="Backend Security & Sharing Integration Required"
        description="Handover text, consent toggles, and access-control tables in this view are local interactive previews. No real external sharing, authentication, encryption, or consent enforcement occurs without teammates' backend services."
      />
    </div>
  );
}
