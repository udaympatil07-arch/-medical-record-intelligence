import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  mediTraceAdapter,
  type MediTraceDataAdapter,
  type MediTraceSnapshot,
  type UploadDocumentInput,
} from '@/services/mediTraceAdapter';
import type {
  BackendEvaluationReportResponse,
  BackendReferenceCoverageResponse,
} from '@/services/backendApi';
import type {
  ClinicalAlert,
  ClinicalDocument,
  ClinicalFact,
  IdentityMismatchWarning,
  ReviewStatus,
} from '@/types/clinical';

interface MediTraceContextValue {
  snapshot: MediTraceSnapshot;
  isLiveBackend: boolean;
  isLoadingBackend: boolean;
  backendModeLabel: string;
  referenceCoverage: BackendReferenceCoverageResponse | null;
  evaluationReport: BackendEvaluationReportResponse | null;
  activePatientId: string;
  setActivePatientId: (id: string) => void;
  selectedAlertId: string | null;
  setSelectedAlertId: (id: string | null) => void;
  selectedFactId: string | null;
  setSelectedFactId: (id: string | null) => void;
  selectedDocumentId: string | null;
  setSelectedDocumentId: (id: string | null) => void;
  isReEvaluating: boolean;
  lastReEvaluationLabel: string;
  reviewAlert: (alertId: string, status: ReviewStatus, reviewerName: string, note: string) => void;
  correctFact: (factId: string, newValue: string, reviewerName: string, reason: string) => void;
  resolveIdentityWarning: (
    warningId: string,
    decision: 'verified_same_patient' | 'rejected_wrong_patient',
    reviewerName: string,
    note: string
  ) => void;
  uploadDocument: (input: UploadDocumentInput) => Promise<ClinicalDocument>;
  uploadSimulatedDocument: (input: UploadDocumentInput) => ClinicalDocument;
  retryFailedDocument: (documentId: string) => void;
  triggerMockReEvaluation: (patientId: string, reason: string) => void;
  refreshLiveBenchmarks: (runAnalysis?: boolean) => Promise<void>;
  toggleConsentRule: (ruleId: string) => void;
  recordHandoverPreviewAudit: (patientId: string, recipientLabel: string, factCount: number) => void;
  resetDemoState: () => void;
}

const MediTraceContext = createContext<MediTraceContextValue | null>(null);

function nowTimestamp(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function mergePatientBundle(
  prev: MediTraceSnapshot,
  bundle: Awaited<ReturnType<MediTraceDataAdapter['fetchPatientBundle']>>
): MediTraceSnapshot {
  const pid = bundle.patient.id;
  return {
    ...prev,
    patients: prev.patients.some((p) => p.id === pid)
      ? prev.patients.map((p) => (p.id === pid ? bundle.patient : p))
      : [bundle.patient, ...prev.patients],
    documents: [...bundle.documents, ...prev.documents.filter((d) => d.patientId !== pid)],
    facts: [...bundle.facts, ...prev.facts.filter((f) => f.patientId !== pid)],
    alerts: [...bundle.alerts, ...prev.alerts.filter((a) => a.patientId !== pid)],
    evolutionChanges: [
      ...bundle.evolutionChanges,
      ...prev.evolutionChanges.filter((e) => e.patientId !== pid),
    ],
    followUps: [...bundle.followUps, ...prev.followUps.filter((f) => f.patientId !== pid)],
    auditEvents: [...bundle.auditEvents, ...prev.auditEvents.filter((a) => a.patientId !== pid)],
  };
}

export function MediTraceProvider({ children }: { children: ReactNode }) {
  const [snapshot, setSnapshot] = useState<MediTraceSnapshot>(() => mediTraceAdapter.loadInitialSnapshot());
  const [isLiveBackend, setIsLiveBackend] = useState<boolean>(false);
  const [isLoadingBackend, setIsLoadingBackend] = useState<boolean>(true);
  const [backendModeLabel, setBackendModeLabel] = useState<string>('Connecting to FastAPI backend…');
  const [referenceCoverage, setReferenceCoverage] =
    useState<BackendReferenceCoverageResponse | null>(null);
  const [evaluationReport, setEvaluationReport] =
    useState<BackendEvaluationReportResponse | null>(null);
  const [activePatientId, setActivePatientId] = useState<string>('pt-eleanor');
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>('alert-ev-allergy');
  const [selectedFactId, setSelectedFactId] = useState<string | null>('fact-ev-allergy-pen');
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>('doc-ev-1');
  const [isReEvaluating, setIsReEvaluating] = useState(false);
  const [lastReEvaluationLabel, setLastReEvaluationLabel] = useState('Baseline synthetic load');
  const hydratedPatientsRef = useRef<Set<string>>(new Set());

  const applyLoadedResult = useCallback(
    (result: Awaited<ReturnType<MediTraceDataAdapter['loadLiveSnapshot']>>) => {
      hydratedPatientsRef.current.clear();
      setSnapshot(result.snapshot);
      setIsLiveBackend(result.isLiveBackend);
      setBackendModeLabel(result.modeLabel);
      setEvaluationReport(result.evaluationReport ?? null);
      setReferenceCoverage(result.referenceCoverage ?? null);

      const defaultPatient =
        result.snapshot.patients.find((p) =>
          result.snapshot.alerts.some((a) => a.patientId === p.id)
        ) ?? result.snapshot.patients[0];

      if (defaultPatient) {
        setActivePatientId(defaultPatient.id);
        const firstAlert = result.snapshot.alerts.find((a) => a.patientId === defaultPatient.id);
        const firstFact = result.snapshot.facts.find((f) => f.patientId === defaultPatient.id);
        const firstDoc = result.snapshot.documents.find((d) => d.patientId === defaultPatient.id);
        setSelectedAlertId(firstAlert?.id ?? null);
        setSelectedFactId(firstFact?.id ?? null);
        setSelectedDocumentId(firstDoc?.id ?? null);
      }

      setLastReEvaluationLabel(
        result.isLiveBackend
          ? `Connected to live FastAPI backend (${nowTimestamp()})`
          : 'Offline synthetic fixtures (Backend unreachable)'
      );
    },
    []
  );

  useEffect(() => {
    let cancelled = false;
    setIsLoadingBackend(true);
    mediTraceAdapter
      .loadLiveSnapshot()
      .then((result) => {
        if (!cancelled) {
          applyLoadedResult(result);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoadingBackend(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [applyLoadedResult]);

  useEffect(() => {
    if (!isLiveBackend || !activePatientId) return;
    if (hydratedPatientsRef.current.has(activePatientId)) return;
    hydratedPatientsRef.current.add(activePatientId);

    let cancelled = false;
    mediTraceAdapter
      .fetchPatientBundle(activePatientId)
      .then((bundle) => {
        if (!cancelled) {
          setSnapshot((prev) => mergePatientBundle(prev, bundle));
        }
      })
      .catch(() => {
        /* keep already-loaded non-explanation summary if transient fetch fails */
      });
    return () => {
      cancelled = true;
    };
  }, [activePatientId, isLiveBackend]);

  const triggerMockReEvaluation = useCallback(
    (patientId: string, reason: string) => {
      setIsReEvaluating(true);
      if (isLiveBackend) {
        mediTraceAdapter
          .reanalyzeLivePatient(patientId)
          .then(({ findingsCount, bundle }) => {
            setSnapshot((prev) => {
              const merged = mergePatientBundle(prev, bundle);
              return {
                ...merged,
                auditEvents: [
                  {
                    id: `aud-${Date.now().toString(36)}`,
                    patientId,
                    timestamp: nowTimestamp(),
                    actor: 'FastAPI Conflict Engine',
                    eventType: 're_evaluation',
                    summary: `Live conflict analysis completed (${findingsCount} findings): ${reason}`,
                    details:
                      'Executed backend conflict & allergy detection across normalized clinical records.',
                  },
                  ...merged.auditEvents,
                ],
              };
            });
            setLastReEvaluationLabel(`Updated ${nowTimestamp()} (FastAPI Live)`);
          })
          .catch((err) => {
            const message = err instanceof Error ? err.message : 'Backend analysis failed';
            setSnapshot((prev) => ({
              ...prev,
              auditEvents: [
                {
                  id: `aud-${Date.now().toString(36)}`,
                  patientId,
                  timestamp: nowTimestamp(),
                  actor: 'FastAPI Conflict Engine',
                  eventType: 're_evaluation',
                  summary: `Live analysis error: ${reason}`,
                  details: message,
                },
                ...prev.auditEvents,
              ],
            }));
          })
          .finally(() => {
            setIsReEvaluating(false);
          });
        return;
      }

      window.setTimeout(() => {
        setSnapshot((prev) => ({
          ...prev,
          auditEvents: [
            {
              id: `aud-${Date.now().toString(36)}`,
              patientId,
              timestamp: nowTimestamp(),
              actor: 'Reconciliation Engine (Simulated)',
              eventType: 're_evaluation',
              summary: `Mock re-evaluation completed: ${reason}`,
              details:
                'Re-checked patient facts, allergy overlaps, follow-up timelines, and duplicate hashes using local synthetic fixtures.',
            },
            ...prev.auditEvents,
          ],
        }));
        setLastReEvaluationLabel(`Updated ${nowTimestamp()} (Simulated)`);
        setIsReEvaluating(false);
      }, 650);
    },
    [isLiveBackend]
  );

  const reviewAlert = useCallback(
    (alertId: string, status: ReviewStatus, reviewerName: string, note: string) => {
      let targetPatientId = activePatientId;
      setSnapshot((prev) => {
        const updatedAlerts: ClinicalAlert[] = prev.alerts.map((a) => {
          if (a.id !== alertId) return a;
          targetPatientId = a.patientId;
          return {
            ...a,
            reviewStatus: status,
            reviewedBy: reviewerName,
            reviewedAt: nowTimestamp(),
            reviewNote: note.trim() || undefined,
          };
        });
        const target = prev.alerts.find((a) => a.id === alertId);
        return {
          ...prev,
          alerts: updatedAlerts,
          auditEvents: [
            {
              id: `aud-${Date.now().toString(36)}`,
              patientId: target?.patientId ?? targetPatientId,
              timestamp: nowTimestamp(),
              actor: reviewerName,
              eventType: 'review_decision',
              summary: `Marked alert "${target?.title ?? alertId}" as ${status.replace('_', ' ')}`,
              details: note.trim() || 'No additional review comment provided.',
              relatedEntityId: alertId,
            },
            ...prev.auditEvents,
          ],
        };
      });
      triggerMockReEvaluation(targetPatientId, `alert review (${status})`);
    },
    [activePatientId, triggerMockReEvaluation]
  );

  const correctFact = useCallback(
    (factId: string, newValue: string, reviewerName: string, reason: string) => {
      let targetPatientId = activePatientId;
      setSnapshot((prev) => {
        const targetFact = prev.facts.find((f) => f.id === factId);
        if (targetFact) targetPatientId = targetFact.patientId;

        const updatedFacts: ClinicalFact[] = prev.facts.map((f) => {
          if (f.id !== factId) return f;
          return {
            ...f,
            correctedValue: newValue.trim(),
            correctedBy: reviewerName,
            correctedAt: nowTimestamp(),
            correctionReason: reason.trim(),
            extractionStatus: 'corrected',
          };
        });

        return {
          ...prev,
          facts: updatedFacts,
          auditEvents: [
            {
              id: `aud-${Date.now().toString(36)}`,
              patientId: targetPatientId,
              timestamp: nowTimestamp(),
              actor: reviewerName,
              eventType: 'fact_correction',
              summary: `Corrected fact "${targetFact?.normalizedTerm ?? factId}"`,
              details: `Original: "${targetFact?.value ?? ''}" → Corrected (mock): "${newValue.trim()}". Reason: ${reason.trim()}`,
              relatedEntityId: factId,
            },
            ...prev.auditEvents,
          ],
        };
      });
      triggerMockReEvaluation(targetPatientId, 'fact correction');
    },
    [activePatientId, triggerMockReEvaluation]
  );

  const resolveIdentityWarning = useCallback(
    (
      warningId: string,
      decision: 'verified_same_patient' | 'rejected_wrong_patient',
      reviewerName: string,
      note: string
    ) => {
      setSnapshot((prev) => {
        const target = prev.identityWarnings.find((w) => w.id === warningId);
        const updatedWarnings: IdentityMismatchWarning[] = prev.identityWarnings.map((w) =>
          w.id === warningId
            ? {
                ...w,
                status: decision,
                resolvedBy: reviewerName,
                resolvedAt: nowTimestamp(),
                resolutionNote: note.trim(),
              }
            : w
        );

        const updatedAlerts = prev.alerts.map((a) => {
          if (a.type === 'identity_mismatch' && a.patientId === target?.patientId) {
            return {
              ...a,
              reviewStatus: decision === 'verified_same_patient' ? ('resolved' as const) : ('confirmed' as const),
              reviewedBy: reviewerName,
              reviewedAt: nowTimestamp(),
              reviewNote: note.trim(),
            };
          }
          return a;
        });

        const updatedDocs = prev.documents.map((d) => {
          if (d.id === target?.documentId) {
            return {
              ...d,
              versionLabel:
                decision === 'verified_same_patient' ? 'ID Verified (Demo)' : 'Quarantined / Rejected',
            };
          }
          return d;
        });

        return {
          ...prev,
          identityWarnings: updatedWarnings,
          alerts: updatedAlerts,
          documents: updatedDocs,
          auditEvents: [
            {
              id: `aud-${Date.now().toString(36)}`,
              patientId: target?.patientId ?? activePatientId,
              timestamp: nowTimestamp(),
              actor: reviewerName,
              eventType: 'identity_resolution',
              summary:
                decision === 'verified_same_patient'
                  ? `Authorised identity match confirmed for ${target?.documentTitle ?? warningId}`
                  : `Rejected mismatched document ${target?.documentTitle ?? warningId} from patient record`,
              details: note.trim() || 'Reviewed secondary identifiers manually.',
              relatedEntityId: warningId,
            },
            ...prev.auditEvents,
          ],
        };
      });
    },
    [activePatientId]
  );

  const uploadSimulatedDocument = useCallback(
    (input: UploadDocumentInput): ClinicalDocument => {
      const { document, extractedFacts, newAlerts } = mediTraceAdapter.buildSimulatedDocument(input);
      setSnapshot((prev) => ({
        ...prev,
        documents: [document, ...prev.documents],
        facts: [...extractedFacts, ...prev.facts],
        alerts: [...newAlerts, ...prev.alerts],
        evolutionChanges: document.processingStatus === 'completed'
          ? [
              {
                id: `evo-sim-${Date.now().toString(36)}`,
                patientId: input.patientId,
                date: document.date,
                changeType: newAlerts.length > 0 ? 'flagged' : 'added',
                title: `Simulated Upload: ${document.title}`,
                afterText: extractedFacts[0]?.rawWording ?? 'Uploaded document indexed (mock).',
                documentId: document.id,
                pageNumber: 1,
              },
              ...prev.evolutionChanges,
            ]
          : prev.evolutionChanges,
        auditEvents: [
          {
            id: `aud-${Date.now().toString(36)}`,
            patientId: input.patientId,
            timestamp: nowTimestamp(),
            actor: 'Demo User (Upload Flow)',
            eventType: 'document_upload',
            summary:
              document.processingStatus === 'failed'
                ? `Simulated upload failed OCR gate: ${document.title}`
                : `Uploaded & indexed ${document.title} (Simulated)`,
            details:
              newAlerts.length > 0
                ? `Re-evaluation surfaced ${newAlerts.length} new simulated alert(s).`
                : 'Document stored in local prototype state.',
            relatedEntityId: document.id,
          },
          ...prev.auditEvents,
        ],
      }));
      if (document.processingStatus === 'completed') {
        triggerMockReEvaluation(input.patientId, `upload of ${document.title}`);
      }
      return document;
    },
    [triggerMockReEvaluation]
  );

  const uploadDocument = useCallback(
    async (input: UploadDocumentInput): Promise<ClinicalDocument> => {
      if (!isLiveBackend || input.simulateFailure) {
        return uploadSimulatedDocument(input);
      }

      setIsReEvaluating(true);
      try {
        const { ingest, bundle } = await mediTraceAdapter.uploadLiveDocument(input);
        const createdDoc =
          bundle.documents.find((d) => d.id === ingest.document.document_id) ??
          bundle.documents[0];

        setSnapshot((prev) => {
          const merged = mergePatientBundle(prev, bundle);
          return {
            ...merged,
            auditEvents: [
              {
                id: `aud-${Date.now().toString(36)}`,
                patientId: input.patientId,
                timestamp: nowTimestamp(),
                actor: 'FastAPI Ingest & Conflict Engine',
                eventType: 'document_upload',
                summary: `Ingested & analyzed ${ingest.document.original_filename ?? input.fileName}`,
                details: `Status: ${ingest.processing_status} · Total findings: ${ingest.findings_count}.`,
                relatedEntityId: ingest.document.document_id,
              },
              ...merged.auditEvents,
            ],
          };
        });
        if (createdDoc) {
          setSelectedDocumentId(createdDoc.id);
        }
        setLastReEvaluationLabel(`Updated ${nowTimestamp()} (FastAPI Live)`);

        // Refresh evaluation metrics quietly in background after ingest
        mediTraceAdapter
          .fetchLiveBenchmarks(false)
          .then(({ benchmarks, report }) => {
            setEvaluationReport(report);
            setSnapshot((prev) => ({ ...prev, benchmarks }));
          })
          .catch(() => {
            /* keep existing benchmarks on transient error */
          });

        return (
          createdDoc ?? {
            id: ingest.document.document_id,
            patientId: input.patientId,
            title: ingest.document.original_filename ?? input.fileName,
            documentType: input.documentType,
            date: new Date().toISOString().slice(0, 10),
            facility: 'FastAPI Backend Upload',
            author: 'Backend Extraction Pipeline',
            language: input.language,
            versionStatus: input.versionStatus,
            versionLabel: 'v1 Extracted (Live)',
            processingStatus:
              ingest.document.processing_status === 'failed' ? 'failed' : 'completed',
            ocrConfidence: 0.96,
            pageCount: 1,
            pages: [],
          }
        );
      } finally {
        setIsReEvaluating(false);
      }
    },
    [isLiveBackend, uploadSimulatedDocument]
  );

  const refreshLiveBenchmarks = useCallback(
    async (runAnalysis = true) => {
      if (!isLiveBackend) return;
      setIsReEvaluating(true);
      try {
        const { benchmarks, report } = await mediTraceAdapter.fetchLiveBenchmarks(runAnalysis);
        setEvaluationReport(report);
        setSnapshot((prev) => ({ ...prev, benchmarks }));
        setLastReEvaluationLabel(`Evaluation refreshed ${nowTimestamp()} (FastAPI Live)`);
      } finally {
        setIsReEvaluating(false);
      }
    },
    [isLiveBackend]
  );

  const retryFailedDocument = useCallback(
    (documentId: string) => {
      let targetPatientId = activePatientId;
      setSnapshot((prev) => {
        const doc = prev.documents.find((d) => d.id === documentId);
        if (doc) targetPatientId = doc.patientId;
        const updatedDocs: ClinicalDocument[] = prev.documents.map((d) =>
          d.id === documentId
            ? {
                ...d,
                processingStatus: 'completed',
                ocrConfidence: 0.89,
                versionLabel: 'v1 Recovered (Simulated)',
                failureReason: undefined,
              }
            : d
        );

        const recoveredFact: ClinicalFact = {
          id: `fact-rec-${Date.now().toString(36)}`,
          patientId: targetPatientId,
          category: 'medication',
          rawWording: doc?.pages[0]?.rawText.slice(0, 120) ?? 'Recovered nasal spray entry',
          normalizedTerm: 'Fluticasone propionate nasal spray (Simulated Recovery)',
          codeSystem: 'RxNorm (fixture)',
          value: '50 mcg daily (Recovered)',
          date: doc?.date ?? '2026-10-14',
          documentId,
          pageNumber: 1,
          sourceExcerpt: doc?.pages[0]?.rawText ?? 'Recovered text after contrast normalization.',
          temporalContext: 'current',
          diagnosticContext: 'confirmed',
          extractionStatus: 'extracted',
          confidenceScore: 0.89,
          confidenceRationale: 'Simulated OCR retry with adaptive thresholding succeeded at 89% confidence.',
        };

        return {
          ...prev,
          documents: updatedDocs,
          facts: [recoveredFact, ...prev.facts],
          auditEvents: [
            {
              id: `aud-${Date.now().toString(36)}`,
              patientId: targetPatientId,
              timestamp: nowTimestamp(),
              actor: 'OCR Recovery Pipeline (Simulated)',
              eventType: 'document_retry',
              summary: `Retried and recovered ${doc?.title ?? documentId}`,
              details: 'Adaptive contrast normalization simulation succeeded; 1 structured fact extracted.',
              relatedEntityId: documentId,
            },
            ...prev.auditEvents,
          ],
        };
      });
      triggerMockReEvaluation(targetPatientId, 'OCR retry recovery');
    },
    [activePatientId, triggerMockReEvaluation]
  );

  const toggleConsentRule = useCallback((ruleId: string) => {
    setSnapshot((prev) => ({
      ...prev,
      consentRules: prev.consentRules.map((r) =>
        r.id === ruleId ? { ...r, granted: !r.granted } : r
      ),
    }));
  }, []);

  const recordHandoverPreviewAudit = useCallback(
    (patientId: string, recipientLabel: string, factCount: number) => {
      setSnapshot((prev) => ({
        ...prev,
        auditEvents: [
          {
            id: `aud-${Date.now().toString(36)}`,
            patientId,
            timestamp: nowTimestamp(),
            actor: 'Clinician Preview (Simulated)',
            eventType: 'handover_preview',
            summary: `Generated source-linked handover preview (${factCount} facts) for ${recipientLabel}`,
            details: 'Local preview only — real external transfer requires backend authentication & encryption.',
          },
          ...prev.auditEvents,
        ],
      }));
    },
    []
  );

  const resetDemoState = useCallback(() => {
    if (isLiveBackend) {
      setIsLoadingBackend(true);
      mediTraceAdapter
        .loadLiveSnapshot()
        .then((result) => {
          applyLoadedResult(result);
        })
        .finally(() => {
          setIsLoadingBackend(false);
        });
      return;
    }
    setSnapshot(mediTraceAdapter.loadInitialSnapshot());
    setActivePatientId('pt-eleanor');
    setSelectedAlertId('alert-ev-allergy');
    setSelectedFactId('fact-ev-allergy-pen');
    setSelectedDocumentId('doc-ev-1');
    setLastReEvaluationLabel('Reset to initial synthetic fixtures');
  }, [applyLoadedResult, isLiveBackend]);

  const value = useMemo<MediTraceContextValue>(
    () => ({
      snapshot,
      isLiveBackend,
      isLoadingBackend,
      backendModeLabel,
      referenceCoverage,
      evaluationReport,
      activePatientId,
      setActivePatientId,
      selectedAlertId,
      setSelectedAlertId,
      selectedFactId,
      setSelectedFactId,
      selectedDocumentId,
      setSelectedDocumentId,
      isReEvaluating,
      lastReEvaluationLabel,
      reviewAlert,
      correctFact,
      resolveIdentityWarning,
      uploadDocument,
      uploadSimulatedDocument,
      retryFailedDocument,
      triggerMockReEvaluation,
      refreshLiveBenchmarks,
      toggleConsentRule,
      recordHandoverPreviewAudit,
      resetDemoState,
    }),
    [
      snapshot,
      isLiveBackend,
      isLoadingBackend,
      backendModeLabel,
      referenceCoverage,
      evaluationReport,
      activePatientId,
      selectedAlertId,
      selectedFactId,
      selectedDocumentId,
      isReEvaluating,
      lastReEvaluationLabel,
      reviewAlert,
      correctFact,
      resolveIdentityWarning,
      uploadDocument,
      uploadSimulatedDocument,
      retryFailedDocument,
      triggerMockReEvaluation,
      refreshLiveBenchmarks,
      toggleConsentRule,
      recordHandoverPreviewAudit,
      resetDemoState,
    ]
  );

  return <MediTraceContext.Provider value={value}>{children}</MediTraceContext.Provider>;
}

export function useMediTrace() {
  const ctx = useContext(MediTraceContext);
  if (!ctx) throw new Error('useMediTrace must be used inside MediTraceProvider');
  return ctx;
}
