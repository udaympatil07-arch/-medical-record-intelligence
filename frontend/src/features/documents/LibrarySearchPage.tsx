import { useMemo, useState } from 'react';
import {
  BookOpen,
  FileSearch,
  Globe,
  RefreshCw,
  Search,
  Sparkles,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import { mediTraceAdapter } from '@/services/mediTraceAdapter';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge, type BadgeTone } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { SourceMarker } from '@/components/ui/EvidenceTrail';
import { Input, Select } from '@/components/ui/FormControls';
import { EmptyState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { WorkspaceStateGate } from '@/components/ui/WorkspaceStateGate';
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
import type { DocumentVersionStatus } from '@/types/clinical';

const versionBadgeMap: Record<DocumentVersionStatus, { tone: BadgeTone; label: string }> = {
  original: { tone: 'navy', label: 'Original' },
  revised: { tone: 'teal', label: 'Revised' },
  duplicate: { tone: 'medium', label: 'Duplicate' },
  superseded: { tone: 'uncertain', label: 'Superseded' },
};

const sampleQueries = [
  'kidney function creatinine',
  'penicillin allergy',
  'warfarin clarithromycin',
  'follow-up CT nodule',
  'metformin discontinued',
  'potassium',
];

export function LibrarySearchPage({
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
    setSelectedDocumentId,
    setSelectedFactId,
    retryFailedDocument,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [nlQuery, setNlQuery] = useState('');
  const [scope, setScope] = useState<'active' | 'all'>('all');
  const [docSearch, setDocSearch] = useState('');
  const [langFilter, setLangFilter] = useState<string>('all');
  const [versionFilter, setVersionFilter] = useState<string>('all');

  const nlResults = useMemo(() => {
    return mediTraceAdapter.searchRecordsNaturalLanguage(
      nlQuery,
      scope === 'active' ? activePatientId : 'all',
      snapshot.facts,
      snapshot.documents
    );
  }, [nlQuery, scope, activePatientId, snapshot.facts, snapshot.documents]);

  const filteredDocs = useMemo(() => {
    const q = docSearch.trim().toLowerCase();
    return snapshot.documents.filter((doc) => {
      if (scope === 'active' && doc.patientId !== activePatientId) return false;
      if (langFilter !== 'all' && doc.language !== langFilter) return false;
      if (versionFilter !== 'all' && doc.versionStatus !== versionFilter) return false;
      if (!q) return true;
      return (
        doc.title.toLowerCase().includes(q) ||
        doc.facility.toLowerCase().includes(q) ||
        doc.documentType.toLowerCase().includes(q) ||
        doc.pages.some((p) => p.rawText.toLowerCase().includes(q))
      );
    });
  }, [snapshot.documents, scope, activePatientId, langFilter, versionFilter, docSearch]);

  if (isLoadingBackend || backendError || snapshot.patients.length === 0) {
    return <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />;
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Corpus Provenance · Multilingual &amp; Version-Tracked
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Document Library &amp; Natural-Language Record Search
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Query extracted clinical facts across facilities and languages, or filter source documents by language, version lineage, and OCR status.
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={() => onNavigate('upload')}>
          Upload More Documents
        </Button>
      </div>

      {/* Natural-Language Record Search */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <FileSearch className="h-5 w-5 text-[#142B29]" />
            <div>
              <CardTitle>Natural-Language Medical-Record Search (Synthetic Results)</CardTitle>
              <CardDescription>
                Searches extracted facts, normalised terms, multilingual translations, and source excerpts locally.
              </CardDescription>
            </div>
          </div>
          <Badge tone="uncertain">Simulated Query Engine</Badge>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="md:col-span-8">
              <Input
                label="Ask or search across clinical records"
                value={nlQuery}
                onChange={(e) => setNlQuery(e.target.value)}
                placeholder="e.g. kidney function creatinine, penicillin allergy, follow-up CT…"
              />
            </div>
            <div className="md:col-span-4">
              <Select
                label="Search Scope"
                value={scope}
                onChange={(e) => setScope(e.target.value as 'active' | 'all')}
              >
                <option value="all">All Fictional Patients</option>
                <option value="active">Active Patient Only</option>
              </Select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-medium text-[#64736F]">Try:</span>
            {sampleQueries.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => setNlQuery(sample)}
                className="rounded-full border border-[#D9E1DC] bg-[#F4F7F4] px-2.5 py-1 text-xs text-[#142B29] hover:border-[#142B29] hover:bg-[#EFF5D4] cursor-pointer"
              >
                {sample}
              </button>
            ))}
          </div>

          {nlQuery.trim() === '' ? (
            <EmptyState
              title="Enter a clinical question or keyword"
              description="Try searching for medications, labs, allergies, or follow-up recommendations across the synthetic patient corpus."
            />
          ) : nlResults.length === 0 ? (
            <EmptyState
              title="No matching synthetic facts found"
              description="Try broader clinical wording or switch Search Scope to All Fictional Patients."
            />
          ) : (
            <div className="space-y-2.5">
              <p className="text-xs font-medium text-[#64736F]">
                Showing {nlResults.length} synthetic result(s)
              </p>
              <div className="divide-y divide-[#E6ECE8] rounded-lg border border-[#D9E1DC]">
                {nlResults.map(({ fact, documentTitle, matchReason }) => {
                  const pt = snapshot.patients.find((p) => p.id === fact.patientId);
                  return (
                    <div
                      key={fact.id}
                      className="flex flex-col gap-2.5 px-4 py-3.5 hover:bg-[#F9FBF9] sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone="navy">{pt?.name ?? fact.patientId}</Badge>
                          <Badge tone="teal">{fact.category}</Badge>
                          <Badge tone={fact.diagnosticContext === 'family_history' || fact.diagnosticContext === 'negated' ? 'uncertain' : 'low'}>
                            {fact.diagnosticContext.replace('_', ' ')}
                          </Badge>
                          <span className="font-mono text-[11px] text-[#64736F]">{fact.date}</span>
                        </div>
                        <p className="text-sm font-semibold text-[#142B29]">
                          {fact.normalizedTerm}
                        </p>
                        <p className="font-mono text-xs text-[#132321]">
                          {fact.correctedValue ?? fact.value} {fact.unit ?? ''}
                          {fact.normalizedValue ? `  →  Normalised: ${fact.normalizedValue} ${fact.normalizedUnit}` : ''}
                        </p>
                        <p className="rounded bg-[#FFF0A6]/65 px-2 py-0.5 font-mono text-xs text-[#132321] inline-block">
                          &ldquo;{fact.sourceExcerpt}&rdquo;
                        </p>
                        <p className="text-[11px] text-[#64736F]">{matchReason}</p>
                      </div>
                      <div className="shrink-0">
                        <SourceMarker
                          docTitle={documentTitle}
                          pageNumber={fact.pageNumber}
                          onClick={() => {
                            setActivePatientId(fact.patientId);
                            setSelectedDocumentId(fact.documentId);
                            setSelectedFactId(fact.id);
                            onNavigate('evidence');
                          }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Document Library */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-[#142B29]" />
            <div>
              <CardTitle>Document Library &amp; Lineage</CardTitle>
              <CardDescription>
                Original, revised, superseded, and duplicate tracking across multilingual records
              </CardDescription>
            </div>
          </div>
          <span className="font-mono text-xs text-[#64736F] tabular-nums">
            {filteredDocs.length} document(s)
          </span>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div className="md:col-span-2">
              <Input
                label="Filter documents"
                value={docSearch}
                onChange={(e) => setDocSearch(e.target.value)}
                placeholder="Search title, facility, or document text…"
              />
            </div>
            <Select
              label="Language"
              value={langFilter}
              onChange={(e) => setLangFilter(e.target.value)}
            >
              <option value="all">All Languages</option>
              <option value="English">English</option>
              <option value="Spanish">Spanish</option>
              <option value="Hindi">Hindi</option>
              <option value="French">French</option>
            </Select>
            <Select
              label="Version / Lineage"
              value={versionFilter}
              onChange={(e) => setVersionFilter(e.target.value)}
            >
              <option value="all">All Versions</option>
              <option value="original">Original</option>
              <option value="revised">Revised</option>
              <option value="duplicate">Duplicate</option>
              <option value="superseded">Superseded</option>
            </Select>
          </div>

          {filteredDocs.length === 0 ? (
            <EmptyState
              title="No documents match your filters"
              description="Adjust language, version status, or search text to inspect documents."
              icon={<Search className="h-5 w-5" />}
            />
          ) : (
            <TableContainer>
              <Table>
                <TableHead>
                  <tr>
                    <TableHeaderCell>Document &amp; Facility</TableHeaderCell>
                    <TableHeaderCell>Patient</TableHeaderCell>
                    <TableHeaderCell>Date</TableHeaderCell>
                    <TableHeaderCell>Language</TableHeaderCell>
                    <TableHeaderCell>Version</TableHeaderCell>
                    <TableHeaderCell>OCR / Status</TableHeaderCell>
                    <TableHeaderCell className="text-right">Action</TableHeaderCell>
                  </tr>
                </TableHead>
                <TableBody>
                  {filteredDocs.map((doc) => {
                    const pt = snapshot.patients.find((p) => p.id === doc.patientId);
                    const ver = versionBadgeMap[doc.versionStatus];
                    return (
                      <TableRow key={doc.id}>
                        <TableCell>
                          <p className="font-semibold text-[#142B29]">{doc.title}</p>
                          <p className="text-xs text-[#64736F]">
                            {doc.documentType} • {doc.facility} • {doc.pageCount} page(s)
                          </p>
                        </TableCell>
                        <TableCell>
                          <p className="text-xs font-medium text-[#132321]">{pt?.name}</p>
                          <p className="font-mono text-[11px] text-[#64736F]">{pt?.mrn}</p>
                        </TableCell>
                        <TableCell className="font-mono text-xs whitespace-nowrap">{doc.date}</TableCell>
                        <TableCell>
                          <Badge tone={doc.language === 'English' ? 'neutral' : 'low'} icon={<Globe className="h-3 w-3" />}>
                            {doc.language}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <Badge tone={ver.tone}>{ver.label}</Badge>
                          <p className="mt-0.5 text-[11px] text-[#64736F]">{doc.versionLabel}</p>
                        </TableCell>
                        <TableCell>
                          {doc.processingStatus === 'failed' ? (
                            <div className="space-y-1">
                              <Badge tone="high" showDefaultIcon>
                                Failed ({Math.round(doc.ocrConfidence * 100)}%)
                              </Badge>
                              <p className="max-w-[210px] text-[11px] text-[#9E1C1C]">
                                {doc.failureReason}
                              </p>
                            </div>
                          ) : (
                            <div className="space-y-0.5">
                              <Badge tone="resolved" showDefaultIcon>
                                Completed
                              </Badge>
                              <p className="font-mono text-[11px] text-[#64736F]">
                                OCR {Math.round(doc.ocrConfidence * 100)}%
                              </p>
                            </div>
                          )}
                        </TableCell>
                        <TableCell className="text-right whitespace-nowrap">
                          {doc.processingStatus === 'failed' ? (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => {
                                retryFailedDocument(doc.id);
                                pushToast({
                                  tone: 'success',
                                  title: 'OCR Retry Succeeded (Simulated)',
                                  description: `${doc.title} is now ready to inspect.`,
                                });
                              }}
                              icon={<RefreshCw className="h-3.5 w-3.5" />}
                            >
                              Retry OCR
                            </Button>
                          ) : (
                            <Button
                              variant="outline-teal"
                              size="sm"
                              onClick={() => {
                                setActivePatientId(doc.patientId);
                                setSelectedDocumentId(doc.id);
                                onNavigate('evidence');
                              }}
                              icon={<Sparkles className="h-3.5 w-3.5" />}
                            >
                              Inspect Pages
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </TableContainer>
          )}

          <UncertaintyNotice
            title="Synthetic Multilingual & Version Fixtures"
            description="Spanish and Hindi original passages are stored alongside English translations for provenance verification. Real multilingual OCR and translation require backend integration."
          />
        </CardContent>
      </Card>
    </div>
  );
}
