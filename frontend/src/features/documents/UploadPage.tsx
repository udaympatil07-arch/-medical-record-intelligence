import { useState, type DragEvent } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  FilePlus2,
  FileUp,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input, Select, Textarea } from '@/components/ui/FormControls';
import { ErrorState, ProcessingState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { useToast } from '@/components/ui/Toast';
import type { ClinicalDocument, DocumentLanguage, DocumentVersionStatus } from '@/types/clinical';
import { cn } from '@/lib/cn';

interface QueuedFileItem {
  localId: string;
  fileName: string;
  sizeLabel: string;
  status: 'queued' | 'processing' | 'completed' | 'failed';
  progress: number;
  stepText: string;
  simulateFailure: boolean;
  errorText?: string;
  createdDocId?: string;
}

const ALLOWED_EXT = ['.pdf', '.png', '.jpg', '.jpeg', '.txt'];

export function UploadPage({ onNavigate }: { onNavigate: (route: NavRouteId) => void }) {
  const {
    snapshot,
    isLiveBackend,
    activePatientId,
    setActivePatientId,
    uploadDocument,
    uploadSimulatedDocument,
    retryFailedDocument,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [documentType, setDocumentType] = useState<ClinicalDocument['documentType']>('Clinic Note');
  const [language, setLanguage] = useState<DocumentLanguage>('English');
  const [versionStatus, setVersionStatus] = useState<DocumentVersionStatus>('original');
  const [sampleText, setSampleText] = useState(
    'Follow-up clinic note: Patient reports taking OTC Ibuprofen 400 mg PRN for knee soreness. Repeat serum potassium 4.6 mmol/L.'
  );
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [queue, setQueue] = useState<QueuedFileItem[]>([]);

  const failedLibraryDocs = snapshot.documents.filter((d) => d.processingStatus === 'failed');

  const enqueueFiles = (
    files: { name: string; sizeBytes: number; simulateFailure?: boolean; textContent?: string }[]
  ) => {
    setValidationError(null);
    const validItems: (QueuedFileItem & { textContent?: string })[] = [];

    for (const f of files) {
      const lower = f.name.toLowerCase();
      const hasValidExt = ALLOWED_EXT.some((ext) => lower.endsWith(ext));
      if (!hasValidExt) {
        setValidationError(`Unsupported file "${f.name}". Accepted formats: ${ALLOWED_EXT.join(', ')}`);
        continue;
      }
      if (f.sizeBytes > 25 * 1024 * 1024) {
        setValidationError(`File "${f.name}" exceeds 25 MB prototype limit.`);
        continue;
      }
      validItems.push({
        localId: `q-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
        fileName: f.name,
        sizeLabel: `${Math.max(12, Math.round(f.sizeBytes / 1024))} KB`,
        status: 'queued',
        progress: 10,
        stepText: isLiveBackend && !f.simulateFailure
          ? 'Queued for FastAPI /api/v1/patients/{id}/documents ingestion'
          : 'Queued for simulated OCR & schema extraction',
        simulateFailure: Boolean(f.simulateFailure),
        textContent: f.textContent,
      });
    }

    if (validItems.length === 0) return;
    setQueue((prev) => [...validItems, ...prev]);

    const liveItems = validItems.filter((item) => isLiveBackend && !item.simulateFailure);
    const simulatedItems = validItems.filter((item) => !isLiveBackend || item.simulateFailure);

    if (liveItems.length > 0) {
      void (async () => {
        for (const item of liveItems) {
          setQueue((prev) =>
            prev.map((q) =>
              q.localId === item.localId
                ? {
                    ...q,
                    status: 'processing',
                    progress: 45,
                    stepText: 'Extracting clinical facts & running conflict detection via FastAPI…',
                  }
                : q
            )
          );
          try {
            const created = await uploadDocument({
              patientId: activePatientId,
              fileName: item.fileName,
              documentType,
              language,
              versionStatus,
              simulateFailure: false,
              sampleContent: item.textContent?.trim() ? item.textContent : sampleText,
            });

            setQueue((prev) =>
              prev.map((q) =>
                q.localId === item.localId
                  ? {
                      ...q,
                      status: created.processingStatus === 'failed' ? 'failed' : 'completed',
                      progress: 100,
                      stepText:
                        created.processingStatus === 'failed'
                          ? 'Backend extraction reported failure'
                          : 'Ingested, normalized & analyzed via FastAPI',
                      errorText: created.failureReason,
                      createdDocId: created.id,
                    }
                  : q
              )
            );

            pushToast({
              tone: created.processingStatus === 'failed' ? 'error' : 'success',
              title:
                created.processingStatus === 'failed'
                  ? `Backend ingest failed: ${item.fileName}`
                  : `Live extraction completed: ${item.fileName}`,
              description:
                created.processingStatus === 'failed'
                  ? created.failureReason ?? 'Check clinical document text payload.'
                  : 'Document saved to backend database and conflict findings refreshed.',
            });
          } catch (err) {
            const message = err instanceof Error ? err.message : 'Backend ingest request failed';
            setQueue((prev) =>
              prev.map((q) =>
                q.localId === item.localId
                  ? {
                      ...q,
                      status: 'failed',
                      progress: 100,
                      stepText: 'FastAPI ingestion request failed',
                      errorText: message,
                    }
                  : q
              )
            );
            pushToast({
              tone: 'error',
              title: `Upload failed: ${item.fileName}`,
              description: message,
            });
          }
        }
      })();
    }

    simulatedItems.forEach((item, index) => {

      const startDelay = 250 + index * 300;
      window.setTimeout(() => {
        setQueue((prev) =>
          prev.map((q) =>
            q.localId === item.localId
              ? { ...q, status: 'processing', progress: 48, stepText: 'Simulated PyMuPDF / Tesseract OCR pass…' }
              : q
          )
        );
      }, startDelay);

      window.setTimeout(() => {
        setQueue((prev) =>
          prev.map((q) =>
            q.localId === item.localId
              ? { ...q, progress: 82, stepText: 'Schema-constrained clinical fact extraction & reconciliation…' }
              : q
          )
        );
      }, startDelay + 550);

      window.setTimeout(() => {
        const created = uploadSimulatedDocument({
          patientId: activePatientId,
          fileName: item.fileName,
          documentType,
          language,
          versionStatus,
          simulateFailure: item.simulateFailure,
          sampleContent: item.textContent?.trim() ? item.textContent : sampleText,
        });

        setQueue((prev) =>
          prev.map((q) =>
            q.localId === item.localId
              ? {
                  ...q,
                  status: created.processingStatus === 'failed' ? 'failed' : 'completed',
                  progress: 100,
                  stepText:
                    created.processingStatus === 'failed'
                      ? 'OCR confidence below threshold (31%)'
                      : 'Completed (Simulated) & added to patient record',
                  errorText: created.failureReason,
                  createdDocId: created.id,
                }
              : q
          )
        );

        pushToast({
          tone: created.processingStatus === 'failed' ? 'error' : 'success',
          title:
            created.processingStatus === 'failed'
              ? `Simulated OCR failed: ${item.fileName}`
              : `Simulated extraction completed: ${item.fileName}`,
          description:
            created.processingStatus === 'failed'
              ? 'Use Retry in the queue to simulate adaptive contrast recovery.'
              : 'Facts indexed and reconciliation re-evaluated locally.',
        });
      }, startDelay + 1100);
    });
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = Array.from(e.dataTransfer.files);
    void Promise.all(
      dropped.map(async (f) => ({
        name: f.name,
        sizeBytes: f.size,
        textContent: f.name.toLowerCase().endsWith('.txt') ? await f.text() : undefined,
      }))
    ).then((list) => enqueueFiles(list));
  };

  const retryQueuedItem = (item: QueuedFileItem) => {
    if (item.createdDocId) {
      retryFailedDocument(item.createdDocId);
    }
    setQueue((prev) =>
      prev.map((q) =>
        q.localId === item.localId
          ? {
              ...q,
              status: 'completed',
              progress: 100,
              errorText: undefined,
              stepText: 'Recovered via simulated contrast normalization & re-indexed',
            }
          : q
      )
    );
    pushToast({
      tone: 'success',
      title: 'Recovery succeeded (Simulated)',
      description: `${item.fileName} is now completed and indexed.`,
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Document Ingestion · Simulated OCR &amp; Extraction Queue
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Multi-Document Upload &amp; OCR Ingestion
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Upload synthetic clinical PDFs or images, inspect simulated OCR/extraction progress, test failure recovery, and trigger dynamic reconciliation.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => onNavigate('library')}>
          Open Document Library
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Upload & Configuration Form */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <CardTitle>Ingestion Staging (Synthetic Demo)</CardTitle>
              <CardDescription>
                Files stay local in browser memory. Never upload real patient data into this prototype.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Select
                label="Target Fictional Patient"
                value={activePatientId}
                onChange={(e) => setActivePatientId(e.target.value)}
              >
                {snapshot.patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.mrn})
                  </option>
                ))}
              </Select>

              <Select
                label="Document Category"
                value={documentType}
                onChange={(e) => setDocumentType(e.target.value as ClinicalDocument['documentType'])}
              >
                <option value="Clinic Note">Clinic Note</option>
                <option value="Discharge Summary">Discharge Summary</option>
                <option value="Lab Report">Lab Report</option>
                <option value="Imaging Report">Imaging Report</option>
                <option value="Medication List">Medication List</option>
                <option value="Referral Scan">Referral Scan</option>
              </Select>

              <Select
                label="Source Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as DocumentLanguage)}
              >
                <option value="English">English</option>
                <option value="Spanish">Spanish</option>
                <option value="Hindi">Hindi</option>
                <option value="French">French</option>
              </Select>

              <Select
                label="Version Status"
                value={versionStatus}
                onChange={(e) => setVersionStatus(e.target.value as DocumentVersionStatus)}
              >
                <option value="original">Original</option>
                <option value="revised">Revised Addendum</option>
                <option value="duplicate">Duplicate Check</option>
              </Select>
            </div>

            <Textarea
              label={
                isLiveBackend
                  ? 'Clinical Document Text Payload (sent to FastAPI unless a .txt file is dropped)'
                  : 'Simulated Extracted Text Preview (for quick demo testing)'
              }
              rows={2}
              value={sampleText}
              onChange={(e) => setSampleText(e.target.value)}
              hint="Include 'Ibuprofen' or 'Potassium 6.1 mmol/L' to watch live backend extraction & conflict rules trigger immediately."
            />

            {/* Drag and Drop Area */}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={cn(
                'flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-7 text-center transition-colors',
                isDragging
                  ? 'border-[#142B29] bg-[#EFF5D4]/60'
                  : 'border-[#C4CFC9] bg-[#F4F7F4] hover:border-[#142B29]'
              )}
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-white text-[#142B29] shadow-xs border border-[#D9E1DC]">
                <FileUp className="h-5 w-5" aria-hidden="true" />
              </div>
              <p className="mt-3 text-sm font-semibold text-[#142B29]">
                Drag and drop multiple files here, or select from disk
              </p>
              <p className="mt-1 text-xs text-[#64736F]">
                Accepted: PDF, PNG, JPG, TXT (up to 25 MB • synthetic test files only)
              </p>
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
                <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-lg border border-[#AFC63E] bg-[#C2D94E] px-3.5 text-sm font-medium text-[#132321] hover:bg-[#B6CE40]">
                  <FilePlus2 className="h-4 w-4" aria-hidden="true" />
                  <span>Choose Files</span>
                  <Input
                    type="file"
                    multiple
                    accept=".pdf,.png,.jpg,.jpeg,.txt"
                    className="sr-only"
                    onChange={(e) => {
                      const selected = Array.from(e.target.files ?? []);
                      e.target.value = '';
                      void Promise.all(
                        selected.map(async (f) => ({
                          name: f.name,
                          sizeBytes: f.size,
                          textContent: f.name.toLowerCase().endsWith('.txt')
                            ? await f.text()
                            : undefined,
                        }))
                      ).then((files) => enqueueFiles(files));
                    }}
                  />
                </label>

                <Button
                  variant="outline-teal"
                  size="md"
                  onClick={() =>
                    enqueueFiles([
                      { name: 'Synthetic_Ortho_Note_Ibuprofen.pdf', sizeBytes: 420 * 1024 },
                      { name: 'Synthetic_Potassium_Check.pdf', sizeBytes: 180 * 1024 },
                    ])
                  }
                  icon={<Sparkles className="h-4 w-4" />}
                >
                  Run Demo Multi-Doc Batch
                </Button>

                <Button
                  variant="secondary"
                  size="md"
                  onClick={() =>
                    enqueueFiles([
                      {
                        name: 'Blurry_Fax_Scan_LowDPI.png',
                        sizeBytes: 310 * 1024,
                        simulateFailure: true,
                      },
                    ])
                  }
                  icon={<AlertOctagon className="h-4 w-4 text-[#C62828]" />}
                >
                  Simulate OCR Failure
                </Button>
              </div>
            </div>

            {validationError ? (
              <ErrorState title="File validation warning" description={validationError} />
            ) : null}
          </CardContent>
        </Card>

        {/* Queue & Failure Recovery Column */}
        <div className="space-y-6 lg:col-span-5">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Upload &amp; Extraction Queue</CardTitle>
                <CardDescription>Live simulated pipeline states (queued → processing → completed/failed)</CardDescription>
              </div>
              {queue.length > 0 ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setQueue([])}
                  icon={<Trash2 className="h-3.5 w-3.5" />}
                >
                  Clear
                </Button>
              ) : null}
            </CardHeader>
            <CardContent className="space-y-3">
              {queue.length === 0 ? (
                <p className="py-6 text-center text-xs text-[#64736F]">
                  No files queued in this session yet. Drop files or click &ldquo;Run Demo Multi-Doc Batch&rdquo;.
                </p>
              ) : (
                queue.map((item) => (
                  <div key={item.localId} className="rounded-lg border border-[#D9E1DC] bg-[#F9FBF9] p-3">
                    {item.status === 'processing' || item.status === 'queued' ? (
                      <ProcessingState
                        title={`${item.fileName} (${item.sizeLabel})`}
                        progress={item.progress}
                        stepLabel={item.stepText}
                        className="border-0 bg-transparent p-0"
                      />
                    ) : item.status === 'failed' ? (
                      <ErrorState
                        title={`Failed: ${item.fileName}`}
                        description={item.errorText ?? item.stepText}
                        onRetry={() => retryQueuedItem(item)}
                        retryLabel="Retry with contrast enhancement"
                        className="p-3"
                      />
                    ) : (
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-start gap-2">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#2E7D32]" />
                          <div>
                            <p className="text-xs font-semibold text-[#142B29]">{item.fileName}</p>
                            <p className="text-[11px] text-[#64736F]">
                              {item.sizeLabel} • {item.stepText}
                            </p>
                          </div>
                        </div>
                        <Badge tone="resolved">Indexed</Badge>
                      </div>
                    )}
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Existing Corpus Failures Requiring Recovery</CardTitle>
                <CardDescription>Documents blocked at OCR quality gate in the synthetic library</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {failedLibraryDocs.length === 0 ? (
                <div className="flex items-center gap-2 text-xs text-[#2E7D32]">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>No failed documents remaining in library.</span>
                </div>
              ) : (
                failedLibraryDocs.map((doc) => {
                  const pt = snapshot.patients.find((p) => p.id === doc.patientId);
                  return (
                    <ErrorState
                      key={doc.id}
                      title={`${doc.title} (${pt?.name ?? doc.patientId})`}
                      description={doc.failureReason ?? 'Low OCR confidence.'}
                      onRetry={() => {
                        retryFailedDocument(doc.id);
                        pushToast({
                          tone: 'success',
                          title: 'Document recovered (Simulated)',
                          description: `${doc.title} processed and extracted 1 clinical fact.`,
                        });
                      }}
                      retryLabel="Retry OCR Recovery"
                    />
                  );
                })
              )}
            </CardContent>
          </Card>

          <UncertaintyNotice
            title="Integration Requirement"
            description="Real PDF parsing (PyMuPDF), OCR (Tesseract), and schema-constrained LLM extraction run in teammates' Python/FastAPI pipeline. This UI demonstrates validation, state transitions, and re-evaluation hooks."
          />
        </div>
      </div>
    </div>
  );
}
