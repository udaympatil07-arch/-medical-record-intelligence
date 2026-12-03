import { useState, type DragEvent } from 'react';
import {
  CheckCircle2,
  FilePlus2,
  FileUp,
  Send,
  Trash2,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input, Select, Textarea } from '@/components/ui/FormControls';
import { ErrorState, ProcessingState, UncertaintyNotice } from '@/components/ui/StatePanels';
import { WorkspaceStateGate } from '@/components/ui/WorkspaceStateGate';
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
  errorText?: string;
  createdDocId?: string;
}

const ALLOWED_EXT = ['.pdf', '.png', '.jpg', '.jpeg', '.txt'];

function inferMimeType(file: File): string {
  if (file.type) return file.type;
  const lower = file.name.toLowerCase();
  if (lower.endsWith('.png')) return 'image/png';
  if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) return 'image/jpeg';
  if (lower.endsWith('.pdf')) return 'application/pdf';
  return 'text/plain';
}

function readFileAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : '';
      const commaIdx = result.indexOf(',');
      resolve(commaIdx >= 0 ? result.slice(commaIdx + 1) : result);
    };
    reader.onerror = () => reject(new Error(`Failed to read "${file.name}"`));
    reader.readAsDataURL(file);
  });
}

async function readUploadFilePayload(file: File): Promise<{
  name: string;
  sizeBytes: number;
  textContent?: string;
  fileBase64?: string;
  mimeType?: string;
}> {
  const lower = file.name.toLowerCase();
  const mimeType = inferMimeType(file);
  if (lower.endsWith('.txt') || mimeType === 'text/plain') {
    return {
      name: file.name,
      sizeBytes: file.size,
      textContent: await file.text(),
      mimeType: 'text/plain',
    };
  }
  const fileBase64 = await readFileAsBase64(file);
  return {
    name: file.name,
    sizeBytes: file.size,
    fileBase64,
    mimeType,
  };
}

export function UploadPage({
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
    uploadDocument,
    retryFailedDocument,
  } = useMediTrace();
  const { pushToast } = useToast();

  const [documentType, setDocumentType] = useState<ClinicalDocument['documentType']>('Clinic Note');
  const [language, setLanguage] = useState<DocumentLanguage>('English');
  const [versionStatus, setVersionStatus] = useState<DocumentVersionStatus>('original');
  const [sampleText, setSampleText] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [queue, setQueue] = useState<QueuedFileItem[]>([]);

  const failedLibraryDocs = snapshot.documents.filter((d) => d.processingStatus === 'failed');

  if (isLoadingBackend || backendError || snapshot.patients.length === 0) {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
          <div>
            <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
              Document Ingestion Pipeline
            </p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
              Upload &amp; Process Medical Records
            </h1>
          </div>
        </div>
        <WorkspaceStateGate onOpenAddPatient={onOpenAddPatient} onNavigate={onNavigate} />
      </div>
    );
  }

  const targetPatientId = activePatientId || snapshot.patients[0]?.id || '';

  const enqueueFiles = (
    files: {
      name: string;
      sizeBytes: number;
      textContent?: string;
      fileBase64?: string;
      mimeType?: string;
    }[]
  ) => {
    setValidationError(null);
    if (!targetPatientId) {
      setValidationError('Please select or create a patient chart first.');
      return;
    }

    const validItems: (QueuedFileItem & {
      textContent?: string;
      fileBase64?: string;
      mimeType?: string;
    })[] = [];

    for (const f of files) {
      const lower = f.name.toLowerCase();
      const hasValidExt = ALLOWED_EXT.some((ext) => lower.endsWith(ext));
      if (!hasValidExt) {
        setValidationError(`Unsupported file "${f.name}". Accepted formats: ${ALLOWED_EXT.join(', ')}`);
        continue;
      }
      if (f.sizeBytes > 25 * 1024 * 1024) {
        setValidationError(`File "${f.name}" exceeds 25 MB upload limit.`);
        continue;
      }
      const payloadText = f.textContent?.trim() || sampleText.trim();
      const hasBinaryFile = Boolean(f.fileBase64?.trim());
      if (!payloadText && !hasBinaryFile) {
        setValidationError(
          `Provide clinical text in the text box below (or upload a .txt/.png/.jpg/.pdf file) for "${f.name}".`
        );
        continue;
      }
      validItems.push({
        localId: `q-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
        fileName: f.name,
        sizeLabel: `${Math.max(1, Math.round(f.sizeBytes / 1024))} KB`,
        status: 'queued',
        progress: 10,
        stepText: 'Queued for FastAPI /api/v1/patients/{id}/documents ingestion',
        textContent: payloadText || undefined,
        fileBase64: f.fileBase64,
        mimeType: f.mimeType,
      });
    }

    if (validItems.length === 0) return;
    setQueue((prev) => [...validItems, ...prev]);

    void (async () => {
      for (const item of validItems) {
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
            patientId: targetPatientId,
            fileName: item.fileName,
            documentType,
            language,
            versionStatus,
            sampleContent: item.textContent,
            fileBase64: item.fileBase64,
            mimeType: item.mimeType,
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
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = Array.from(e.dataTransfer.files);
    void Promise.all(dropped.map((f) => readUploadFilePayload(f)))
      .then((list) => enqueueFiles(list))
      .catch((err) => {
        setValidationError(err instanceof Error ? err.message : 'Unable to read dropped file.');
      });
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
            Document Ingestion · FastAPI Extraction &amp; Conflict Pipeline
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Multi-Document Upload &amp; Clinical Extraction
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Upload synthetic clinical `.txt` notes or paste document text to extract records, normalize drugs/labs, and trigger reconciliation.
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
              <CardTitle>Document Ingestion</CardTitle>
              <CardDescription>
                Submitted directly to FastAPI. Enter synthetic or de-identified records only.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Select
                label="Target Patient"
                value={targetPatientId}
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
              label="Clinical Document Text Payload (Optional when attaching a file)"
              rows={3}
              value={sampleText}
              onChange={(e) => setSampleText(e.target.value)}
              placeholder="Paste clinical note text here (optional when uploading PNG, JPG, PDF, or TXT files below)."
              hint="PNG, JPG, PDF, and TXT files extract directly on upload. Or paste text here and click Ingest Pasted Text."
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
                Accepted: PDF, PNG, JPG, TXT (up to 25 MB • synthetic or de-identified files only)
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
                      void Promise.all(selected.map((f) => readUploadFilePayload(f)))
                        .then((files) => enqueueFiles(files))
                        .catch((err) => {
                          setValidationError(
                            err instanceof Error ? err.message : 'Unable to read selected file.'
                          );
                        });
                    }}
                  />
                </label>

                <Button
                  variant="outline-teal"
                  size="md"
                  disabled={!sampleText.trim()}
                  onClick={() =>
                    enqueueFiles([
                      {
                        name: `clinical_note_${Date.now().toString(36)}.txt`,
                        sizeBytes: sampleText.trim().length,
                        textContent: sampleText.trim(),
                      },
                    ])
                  }
                  icon={<Send className="h-4 w-4" />}
                >
                  Ingest Pasted Text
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
