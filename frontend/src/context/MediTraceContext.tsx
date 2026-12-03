import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import {
  mediTraceAdapter,
  type MediTraceSnapshot,
  type UploadDocumentInput,
} from '@/services/mediTraceAdapter';
import type {
  ClinicalAlert,
  ClinicalDocument,
  ClinicalFact,
  IdentityMismatchWarning,
  ReviewStatus,
} from '@/types/clinical';

interface MediTraceContextValue {
  snapshot: MediTraceSnapshot;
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
  uploadSimulatedDocument: (input: UploadDocumentInput) => ClinicalDocument;
  retryFailedDocument: (documentId: string) => void;
  triggerMockReEvaluation: (patientId: string, reason: string) => void;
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

export function MediTraceProvider({ children }: { children: ReactNode }) {
  const [snapshot, setSnapshot] = useState<MediTraceSnapshot>(() => mediTraceAdapter.loadInitialSnapshot());
  const [activePatientId, setActivePatientId] = useState<string>('pt-eleanor');
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>('alert-ev-allergy');
  const [selectedFactId, setSelectedFactId] = useState<string | null>('fact-ev-allergy-pen');
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>('doc-ev-1');
  const [isReEvaluating, setIsReEvaluating] = useState(false);
  const [lastReEvaluationLabel, setLastReEvaluationLabel] = useState('Baseline synthetic load');

  const triggerMockReEvaluation = useCallback((patientId: string, reason: string) => {
    setIsReEvaluating(true);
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
            details: 'Re-checked patient facts, allergy overlaps, follow-up timelines, and duplicate hashes using local synthetic fixtures.',
          },
          ...prev.auditEvents,
        ],
      }));
      setLastReEvaluationLabel(`Updated ${nowTimestamp()} (Simulated)`);
      setIsReEvaluating(false);
    }, 650);
  }, []);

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
    setSnapshot(mediTraceAdapter.loadInitialSnapshot());
    setActivePatientId('pt-eleanor');
    setSelectedAlertId('alert-ev-allergy');
    setSelectedFactId('fact-ev-allergy-pen');
    setSelectedDocumentId('doc-ev-1');
    setLastReEvaluationLabel('Reset to initial synthetic fixtures');
  }, []);

  const value = useMemo<MediTraceContextValue>(
    () => ({
      snapshot,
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
      uploadSimulatedDocument,
      retryFailedDocument,
      triggerMockReEvaluation,
      toggleConsentRule,
      recordHandoverPreviewAudit,
      resetDemoState,
    }),
    [
      snapshot,
      activePatientId,
      selectedAlertId,
      selectedFactId,
      selectedDocumentId,
      isReEvaluating,
      lastReEvaluationLabel,
      reviewAlert,
      correctFact,
      resolveIdentityWarning,
      uploadSimulatedDocument,
      retryFailedDocument,
      triggerMockReEvaluation,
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
