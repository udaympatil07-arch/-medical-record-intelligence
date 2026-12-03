import {
  DETECTIVE_CASES,
  GOLDEN_BAY_SCENARIO,
  NEAR_MISS_SCENARIO,
  SYNTHETIC_ALERTS,
  SYNTHETIC_AUDIT_EVENTS,
  SYNTHETIC_BENCHMARKS,
  SYNTHETIC_CONSENT_RULES,
  SYNTHETIC_DOCUMENTS,
  SYNTHETIC_EVOLUTION,
  SYNTHETIC_FACTS,
  SYNTHETIC_FOLLOWUPS,
  SYNTHETIC_IDENTITY_WARNINGS,
  SYNTHETIC_IMAGING_REPORTS,
  SYNTHETIC_KNOWLEDGE_REFS,
  SYNTHETIC_PATIENTS,
} from '@/data/syntheticFixtures';
import type {
  AuditEvent,
  BenchmarkMetricItem,
  ClinicalAlert,
  ClinicalDocument,
  ClinicalFact,
  ConsentRule,
  DetectiveCase,
  DocumentLanguage,
  DocumentVersionStatus,
  EvolutionChangeItem,
  FollowUpItem,
  GoldenBayScenario,
  IdentityMismatchWarning,
  ImagingReport,
  KnowledgeReference,
  NaturalLanguageSearchResult,
  NearMissScenario,
  Patient,
  ReviewStatus,
} from '@/types/clinical';

export interface MediTraceSnapshot {
  patients: Patient[];
  documents: ClinicalDocument[];
  facts: ClinicalFact[];
  imagingReports: ImagingReport[];
  alerts: ClinicalAlert[];
  followUps: FollowUpItem[];
  identityWarnings: IdentityMismatchWarning[];
  evolutionChanges: EvolutionChangeItem[];
  auditEvents: AuditEvent[];
  knowledgeRefs: KnowledgeReference[];
  consentRules: ConsentRule[];
  benchmarks: BenchmarkMetricItem[];
  goldenBayScenario: GoldenBayScenario;
  nearMissScenario: NearMissScenario;
  detectiveCases: DetectiveCase[];
}

export interface UploadDocumentInput {
  patientId: string;
  fileName: string;
  documentType: ClinicalDocument['documentType'];
  language: DocumentLanguage;
  versionStatus: DocumentVersionStatus;
  simulateFailure?: boolean;
  sampleContent?: string;
}

/**
 * Integration boundary for MediTrace.
 * Teammates' FastAPI / PostgreSQL / OCR / Reconciliation services can implement
 * this interface later without changing UI components.
 */
export interface MediTraceDataAdapter {
  readonly modeLabel: string;
  readonly isLiveBackend: boolean;
  loadInitialSnapshot(): MediTraceSnapshot;
  searchRecordsNaturalLanguage(
    query: string,
    patientId: string | 'all',
    facts: ClinicalFact[],
    documents: ClinicalDocument[]
  ): NaturalLanguageSearchResult[];
  buildSimulatedDocument(input: UploadDocumentInput): {
    document: ClinicalDocument;
    extractedFacts: ClinicalFact[];
    newAlerts: ClinicalAlert[];
  };
}

class SyntheticMediTraceAdapter implements MediTraceDataAdapter {
  readonly modeLabel = 'Simulated Local Synthetic Fixtures (No Backend Connected)';
  readonly isLiveBackend = false;

  loadInitialSnapshot(): MediTraceSnapshot {
    return {
      patients: structuredClone(SYNTHETIC_PATIENTS),
      documents: structuredClone(SYNTHETIC_DOCUMENTS),
      facts: structuredClone(SYNTHETIC_FACTS),
      imagingReports: structuredClone(SYNTHETIC_IMAGING_REPORTS),
      alerts: structuredClone(SYNTHETIC_ALERTS),
      followUps: structuredClone(SYNTHETIC_FOLLOWUPS),
      identityWarnings: structuredClone(SYNTHETIC_IDENTITY_WARNINGS),
      evolutionChanges: structuredClone(SYNTHETIC_EVOLUTION),
      auditEvents: structuredClone(SYNTHETIC_AUDIT_EVENTS),
      knowledgeRefs: structuredClone(SYNTHETIC_KNOWLEDGE_REFS),
      consentRules: structuredClone(SYNTHETIC_CONSENT_RULES),
      benchmarks: structuredClone(SYNTHETIC_BENCHMARKS),
      goldenBayScenario: structuredClone(GOLDEN_BAY_SCENARIO),
      nearMissScenario: structuredClone(NEAR_MISS_SCENARIO),
      detectiveCases: structuredClone(DETECTIVE_CASES),
    };
  }

  searchRecordsNaturalLanguage(
    query: string,
    patientId: string | 'all',
    facts: ClinicalFact[],
    documents: ClinicalDocument[]
  ): NaturalLanguageSearchResult[] {
    const trimmed = query.trim().toLowerCase();
    if (!trimmed) return [];

    const docMap = new Map(documents.map((d) => [d.id, d]));

    // Simple synonym expansion for synthetic demo search
    const expansions: Record<string, string[]> = {
      kidney: ['creatinine', 'ckd', 'egfr', 'renal', 'nephrology'],
      renal: ['creatinine', 'ckd', 'egfr', 'kidney'],
      allergy: ['penicillin', 'hives', 'urticaria', 'allergy'],
      blood: ['warfarin', 'inr', 'anticoagulation', 'clarithromycin'],
      diabetes: ['hba1c', 'diabetes', 'metformin', 'retinopathy', 'glicosilada'],
      lung: ['chest ct', 'nodule', 'bronchial', 'asthma', 'radiograph'],
      thyroid: ['tsh', 'hypothyroidism', 'graves'],
      potassium: ['potassium', 'spironolactone', 'lisinopril', 'पोटैशियम'],
    };

    const tokens = trimmed.split(/\s+/).filter(Boolean);
    const expandedTerms = new Set<string>(tokens);
    for (const token of tokens) {
      for (const [key, syns] of Object.entries(expansions)) {
        if (token.includes(key) || syns.some((s) => s.includes(token))) {
          expandedTerms.add(key);
          syns.forEach((s) => expandedTerms.add(s));
        }
      }
    }

    return facts
      .filter((fact) => patientId === 'all' || fact.patientId === patientId)
      .map((fact) => {
        const doc = docMap.get(fact.documentId);
        const haystack = [
          fact.rawWording,
          fact.normalizedTerm,
          fact.value,
          fact.unit ?? '',
          fact.sourceExcerpt,
          fact.diagnosticContext,
          fact.temporalContext,
          doc?.title ?? '',
        ]
          .join(' ')
          .toLowerCase();

        const matchedTokens = Array.from(expandedTerms).filter((t) => haystack.includes(t));
        if (matchedTokens.length === 0) return null;

        return {
          fact,
          documentTitle: doc?.title ?? fact.documentId,
          matchReason: `Matched synthetic query terms: ${matchedTokens.slice(0, 4).join(', ')}`,
        };
      })
      .filter((item): item is NaturalLanguageSearchResult => item !== null);
  }

  buildSimulatedDocument(input: UploadDocumentInput): {
    document: ClinicalDocument;
    extractedFacts: ClinicalFact[];
    newAlerts: ClinicalAlert[];
  } {
    const idSuffix = `${Date.now().toString(36).slice(-4)}`;
    const docId = `doc-sim-${idSuffix}`;
    const today = '2026-11-19';
    const baseText =
      input.sampleContent?.trim() ||
      `Simulated OCR extraction for ${input.fileName}. Patient follow-up lab panel: Serum Potassium 4.7 mmol/L (Ref 3.5–5.1). Medication review notes Ibuprofen 400 mg PRN discussed.`;

    const doc: ClinicalDocument = {
      id: docId,
      patientId: input.patientId,
      title: input.fileName.replace(/\.[^.]+$/, '') || 'Uploaded Clinical Document',
      documentType: input.documentType,
      date: today,
      facility: 'Simulated Local Upload',
      author: 'User Demo Upload',
      language: input.language,
      versionStatus: input.versionStatus,
      versionLabel: input.versionStatus === 'revised' ? 'v2 Revised (Demo)' : 'v1 Uploaded (Demo)',
      processingStatus: input.simulateFailure ? 'failed' : 'completed',
      ocrConfidence: input.simulateFailure ? 0.31 : 0.93,
      failureReason: input.simulateFailure
        ? 'Simulated OCR failure: low scan contrast / skewed page. Click Retry to simulate recovery.'
        : undefined,
      pageCount: 1,
      pages: [
        {
          pageNumber: 1,
          sectionTitle: 'Simulated Document Page 1',
          rawText: baseText,
          originalLanguageText: input.language !== 'English' ? baseText : undefined,
          translatedEnglishText:
            input.language !== 'English'
              ? `[Simulated English preview] ${baseText}`
              : undefined,
          highlights: [
            {
              id: `hl-${idSuffix}`,
              text: baseText.slice(0, Math.min(90, baseText.length)),
              factId: `fact-sim-${idSuffix}`,
            },
          ],
        },
      ],
    };

    if (input.simulateFailure) {
      return { document: doc, extractedFacts: [], newAlerts: [] };
    }

    const extractedFact: ClinicalFact = {
      id: `fact-sim-${idSuffix}`,
      patientId: input.patientId,
      category: input.documentType === 'Lab Report' ? 'lab' : 'medication',
      rawWording: baseText.slice(0, 110),
      normalizedTerm:
        input.documentType === 'Lab Report'
          ? 'Simulated Uploaded Lab Observation'
          : 'Ibuprofen / NSAID Mention (Simulated Upload)',
      codeSystem: 'Demo Fixture',
      value: input.documentType === 'Lab Report' ? '4.7 mmol/L (Simulated)' : 'Ibuprofen 400 mg PRN (Simulated)',
      date: today,
      documentId: docId,
      pageNumber: 1,
      sourceExcerpt: baseText,
      temporalContext: 'current',
      diagnosticContext: 'confirmed',
      extractionStatus: 'extracted',
      confidenceScore: 0.91,
      confidenceRationale: 'Simulated frontend upload fixture — replace with backend schema-constrained extraction.',
    };

    const newAlerts: ClinicalAlert[] = [];
    if (input.patientId === 'pt-eleanor' && baseText.toLowerCase().includes('ibuprofen')) {
      newAlerts.push({
        id: `alert-sim-${idSuffix}`,
        patientId: input.patientId,
        type: 'drug_interaction',
        title: 'Simulated Re-Evaluation: Warfarin + NSAID (Ibuprofen) Mention',
        summary: 'Newly uploaded document mentions Ibuprofen 400 mg PRN while Warfarin 5 mg daily is active on the patient record.',
        whyFlagged: 'Dynamic mock re-evaluation detected an NSAID entry alongside active anticoagulation.',
        reviewPriority: 'high',
        reviewStatus: 'open',
        relatedFactIds: ['fact-ev-warfarin', extractedFact.id],
        evidenceRefs: [
          {
            documentId: 'doc-ev-1',
            documentTitle: 'Primary Care Annual Intake & Allergy Summary',
            pageNumber: 2,
            excerpt: 'Current Anticoagulation: Warfarin 5 mg PO once daily (INR goal 2.0-3.0).',
            roleLabel: 'Baseline Anticoagulant',
          },
          {
            documentId: docId,
            documentTitle: doc.title,
            pageNumber: 1,
            excerpt: baseText,
            roleLabel: 'Newly Uploaded Entry',
          },
        ],
        confidenceScore: 0.89,
        uncertaintyExplanation: 'Simulated re-evaluation result from frontend upload demo; requires backend clinical rule verification.',
        suggestedVerification: 'Verify whether patient is taking OTC NSAIDs alongside Warfarin.',
      });
    }

    return { document: doc, extractedFacts: [extractedFact], newAlerts };
  }
}

export const mediTraceAdapter: MediTraceDataAdapter = new SyntheticMediTraceAdapter();

export function getReviewStatusLabel(status: ReviewStatus): string {
  switch (status) {
    case 'open':
      return 'Open for review';
    case 'confirmed':
      return 'Confirmed';
    case 'false_positive':
      return 'False positive';
    case 'intentional':
      return 'Intentional / accepted';
    case 'resolved':
      return 'Resolved';
  }
}
