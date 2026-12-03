import { AlertTriangle, CheckCircle2, Clock, FileText, ShieldAlert, Sparkles } from 'lucide-react';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge, type BadgeTone } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import type {
  ClinicalAlert,
  ClinicalDocument,
  ClinicalFact,
  DocumentProcessingStatus,
} from '@/types/clinical';

export function getDocumentStatusMeta(
  status: DocumentProcessingStatus,
  extractedCount?: number
): { tone: BadgeTone; label: string } {
  switch (status) {
    case 'queued':
    case 'pending':
      return { tone: 'neutral', label: 'Queued' };
    case 'processing':
      return { tone: 'teal', label: 'Processing…' };
    case 'completed_no_report':
      return { tone: 'medium', label: 'No Report Text · Clinician Review' };
    case 'ocr_unavailable':
      return { tone: 'high', label: 'OCR Unavailable' };
    case 'failed':
      return { tone: 'high', label: 'Failed' };
    case 'completed':
    default:
      return {
        tone: 'resolved',
        label:
          typeof extractedCount === 'number'
            ? `Completed · ${extractedCount} item${extractedCount === 1 ? '' : 's'}`
            : 'Completed',
      };
  }
}

interface DocumentReportPanelProps {
  document: ClinicalDocument;
  facts: ClinicalFact[];
  alerts: ClinicalAlert[];
  onNavigate?: (route: NavRouteId) => void;
  onSelectForEvidence?: (documentId: string) => void;
}

export function DocumentReportPanel({
  document,
  facts,
  alerts,
  onNavigate,
  onSelectForEvidence,
}: DocumentReportPanelProps) {
  const statusMeta = getDocumentStatusMeta(document.processingStatus, facts.length);
  const rawText = document.rawText ?? document.pages[0]?.rawText ?? '';
  const qualityPct =
    typeof document.textQuality === 'number'
      ? `${Math.round(document.textQuality * 100)}%`
      : `${Math.round(document.ocrConfidence * 100)}%`;

  const groupedFacts = {
    medications: facts.filter((f) => f.category === 'medication'),
    labs: facts.filter((f) => f.category === 'lab'),
    diagnoses: facts.filter((f) => f.category === 'condition'),
    allergies: facts.filter((f) => f.category === 'allergy'),
  };

  return (
    <Card>
      <CardHeader>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <FileText className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
            <CardTitle>{document.title}</CardTitle>
            <Badge tone={statusMeta.tone} showDefaultIcon>
              {statusMeta.label}
            </Badge>
            {document.extractorUsed ? (
              <Badge tone="neutral">{document.extractorUsed}</Badge>
            ) : null}
            <Badge tone="neutral">Text quality {qualityPct}</Badge>
          </div>
          <CardDescription>
            {document.documentType} · {document.id} · Uploaded {document.date}
          </CardDescription>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onNavigate ? (
            <>
              <Button variant="secondary" size="sm" onClick={() => onNavigate('patient')}>
                Patient Workspace
              </Button>
              <Button variant="secondary" size="sm" onClick={() => onNavigate('radar')}>
                Error Radar ({alerts.length})
              </Button>
              <Button
                variant="outline-teal"
                size="sm"
                icon={<Sparkles className="h-3.5 w-3.5" />}
                onClick={() => {
                  onSelectForEvidence?.(document.id);
                  onNavigate('evidence');
                }}
              >
                Evidence Audit
              </Button>
            </>
          ) : null}
        </div>
      </CardHeader>

      <CardContent className="space-y-5">
        {document.processingStatus === 'completed_no_report' ? (
          <div className="flex items-start gap-2.5 rounded-xl border border-[#F3D7A4] bg-[#FFF4E0] px-4 py-3 text-xs text-[#7D4A00]">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#B26A00]" />
            <div>
              <p className="font-semibold">
                Imaging study or scan without readable report text — flagged for clinician review
              </p>
              <p className="mt-0.5">
                {document.failureReason ??
                  'No readable report text or clinical items could be extracted. The image was not diagnostically interpreted.'}
              </p>
            </div>
          </div>
        ) : null}

        {document.processingStatus === 'ocr_unavailable' || document.processingStatus === 'failed' ? (
          <div className="flex items-start gap-2.5 rounded-xl border border-[#F5C2BF] bg-[#FDECEA] px-4 py-3 text-xs text-[#9E1C1C]">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C62828]" />
            <div>
              <p className="font-semibold">
                {document.processingStatus === 'ocr_unavailable'
                  ? 'OCR & Vision LLM Unavailable'
                  : 'Document Processing Failed'}
              </p>
              <p className="mt-0.5">
                {document.failureReason ??
                  'Configure an active vision LLM key in backend/.env or ensure local OCR is available.'}
              </p>
            </div>
          </div>
        ) : null}

        {document.processingStatus === 'processing' || document.processingStatus === 'pending' ? (
          <div className="flex items-center gap-2 rounded-xl border border-[#D9E1DC] bg-[#F4F7F4] px-4 py-3 text-xs text-[#142B29]">
            <Clock className="h-4 w-4 animate-spin text-[#142B29]" />
            <span>Extraction is still processing and refreshing automatically…</span>
          </div>
        ) : null}

        {/* Extracted Raw Text */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#142B29]">
              Extracted Raw Text
            </h3>
            <span className="font-mono text-[11px] text-[#64736F]">
              {rawText.trim() ? `${rawText.trim().length} characters` : '0 characters'}
            </span>
          </div>
          {rawText.trim() ? (
            <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap rounded-xl border border-[#D9E1DC] bg-[#F9FBF9] p-3.5 font-mono text-xs leading-relaxed text-[#132321]">
              {rawText}
            </pre>
          ) : (
            <div className="rounded-xl border border-dashed border-[#D9E1DC] bg-[#F9FBF9] px-4 py-3 text-xs text-[#64736F]">
              No readable text extracted from this upload.
            </div>
          )}
          {document.extractionNotes && document.extractionNotes.length > 0 ? (
            <ul className="space-y-1 text-[11px] text-[#64736F]">
              {document.extractionNotes.map((note, idx) => (
                <li key={idx}>• {note}</li>
              ))}
            </ul>
          ) : null}
        </div>

        {/* Structured Extracted Items */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#142B29]">
              Structured Extracted Items ({facts.length})
            </h3>
          </div>

          {facts.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#D9E1DC] bg-[#F9FBF9] px-4 py-3 text-xs text-[#64736F]">
              No structured medications, lab results, diagnoses, or allergies were extracted from this document.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {(
                [
                  { label: 'Medications', items: groupedFacts.medications },
                  { label: 'Lab Results', items: groupedFacts.labs },
                  { label: 'Diagnoses', items: groupedFacts.diagnoses },
                  { label: 'Allergies', items: groupedFacts.allergies },
                ] as const
              )
                .filter((group) => group.items.length > 0)
                .map((group) => (
                  <div
                    key={group.label}
                    className="rounded-xl border border-[#D9E1DC] bg-[#F9FBF9] p-3 space-y-2"
                  >
                    <p className="text-xs font-semibold text-[#142B29]">
                      {group.label} ({group.items.length})
                    </p>
                    <div className="space-y-2">
                      {group.items.map((fact) => (
                        <div
                          key={fact.id}
                          className="rounded-lg border border-[#E6ECE8] bg-white p-2.5 text-xs space-y-1"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-[#142B29]">
                              {fact.normalizedTerm}
                            </span>
                            <Badge tone={fact.extractionStatus === 'requires_review' ? 'medium' : 'resolved'}>
                              {Math.round(fact.confidenceScore * 100)}%
                            </Badge>
                          </div>
                          <p className="font-mono text-[11px] text-[#132321]">
                            {fact.value}
                            {fact.unit ? ` ${fact.unit}` : ''}
                            {fact.normalizedValue && fact.normalizedUnit
                              ? ` (norm: ${fact.normalizedValue} ${fact.normalizedUnit})`
                              : ''}
                          </p>
                          <p className="rounded bg-[#FFF0A6]/60 px-2 py-1 font-mono text-[11px] text-[#132321]">
                            Excerpt: &ldquo;{fact.sourceExcerpt}&rdquo;
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </div>

        {/* Findings & Conflicts */}
        <div className="space-y-2.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#142B29]">
            Findings &amp; Evidence ({alerts.length})
          </h3>
          {alerts.length === 0 ? (
            <div className="flex items-center gap-2 rounded-xl border border-[#D9E1DC] bg-[#F4F7F4] px-4 py-3 text-xs text-[#2E7D32]">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>No conflicts or missing-info alerts triggered by this document.</span>
            </div>
          ) : (
            <div className="space-y-2.5">
              {alerts.map((alert) => (
                <div
                  key={alert.id}
                  className="rounded-xl border border-[#D9E1DC] bg-white p-3.5 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#142B29]">{alert.title}</span>
                    <Badge tone={alert.reviewPriority} showDefaultIcon>
                      {alert.reviewPriority} priority
                    </Badge>
                  </div>
                  <p className="text-[#132321]">{alert.summary}</p>
                  {alert.evidenceRefs.length > 0 ? (
                    <div className="space-y-1">
                      {alert.evidenceRefs.map((ev, idx) => (
                        <p
                          key={idx}
                          className="rounded bg-[#FFF0A6]/60 px-2 py-1 font-mono text-[11px] text-[#132321]"
                        >
                          [{ev.roleLabel}] &ldquo;{ev.excerpt}&rdquo;
                        </p>
                      ))}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
