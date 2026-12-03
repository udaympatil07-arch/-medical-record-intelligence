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
import {
  backendApi,
  type BackendDocumentIngestResponse,
  type BackendDocumentType,
  type BackendEvaluationReportResponse,
  type BackendFinding,
  type BackendFindingType,
  type BackendPatientUnifiedSummaryResponse,
  type BackendReferenceCoverageResponse,
} from '@/services/backendApi';
import type {
  AlertType,
  AuditEvent,
  BenchmarkMetricItem,
  ClinicalAlert,
  ClinicalDocument,
  ClinicalFact,
  ConsentRule,
  DetectiveCase,
  DiagnosticContext,
  DocumentLanguage,
  DocumentVersionStatus,
  EvolutionChangeItem,
  FactCategory,
  FollowUpItem,
  GoldenBayScenario,
  IdentityMismatchWarning,
  ImagingReport,
  KnowledgeReference,
  NaturalLanguageSearchResult,
  NearMissScenario,
  Patient,
  ReviewPriority,
  ReviewStatus,
  TemporalContext,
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

export interface LiveSnapshotLoadResult {
  snapshot: MediTraceSnapshot;
  isLiveBackend: boolean;
  modeLabel: string;
  evaluationReport?: BackendEvaluationReportResponse | null;
  referenceCoverage?: BackendReferenceCoverageResponse | null;
}

/**
 * Integration boundary for MediTrace.
 * Supports both live FastAPI backend HTTP calls and offline synthetic fixture fallback.
 */
export interface MediTraceDataAdapter {
  readonly modeLabel: string;
  readonly isLiveBackend: boolean;
  loadInitialSnapshot(): MediTraceSnapshot;
  loadLiveSnapshot(): Promise<LiveSnapshotLoadResult>;
  fetchPatientBundle(patientId: string): Promise<{
    patient: Patient;
    documents: ClinicalDocument[];
    facts: ClinicalFact[];
    alerts: ClinicalAlert[];
    evolutionChanges: EvolutionChangeItem[];
    followUps: FollowUpItem[];
    auditEvents: AuditEvent[];
  }>;
  uploadLiveDocument(input: UploadDocumentInput): Promise<{
    ingest: BackendDocumentIngestResponse;
    bundle: Awaited<ReturnType<MediTraceDataAdapter['fetchPatientBundle']>>;
  }>;
  reanalyzeLivePatient(patientId: string): Promise<{
    findingsCount: number;
    bundle: Awaited<ReturnType<MediTraceDataAdapter['fetchPatientBundle']>>;
  }>;
  fetchLiveBenchmarks(runAnalysis?: boolean): Promise<{
    benchmarks: BenchmarkMetricItem[];
    report: BackendEvaluationReportResponse;
  }>;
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

function mapFrontendDocTypeToBackend(docType: ClinicalDocument['documentType']): BackendDocumentType {
  switch (docType) {
    case 'Medication List':
      return 'prescription';
    case 'Lab Report':
      return 'lab_report';
    case 'Discharge Summary':
      return 'discharge_summary';
    case 'Imaging Report':
      return 'imaging_report';
    case 'Clinic Note':
    case 'Referral Scan':
    default:
      return 'clinical_record';
  }
}

function mapBackendDocTypeToFrontend(
  docType?: BackendDocumentType | null
): ClinicalDocument['documentType'] {
  switch (docType) {
    case 'prescription':
      return 'Medication List';
    case 'lab_report':
      return 'Lab Report';
    case 'discharge_summary':
      return 'Discharge Summary';
    case 'imaging_report':
      return 'Imaging Report';
    case 'clinical_record':
    default:
      return 'Clinic Note';
  }
}

function mapFindingTypeToAlertType(findingType: BackendFindingType): AlertType {
  switch (findingType) {
    case 'allergy_conflict':
      return 'allergy_conflict';
    case 'drug_interaction':
      return 'drug_interaction';
    case 'contradictory_diagnosis':
      return 'medication_discrepancy';
    case 'abnormal_lab':
      return 'lab_trend_anomaly';
    case 'missing_info':
      return 'data_gap';
    case 'duplicate':
      return 'duplicate_record';
    case 'unrecognised_item':
    default:
      return 'diagnostic_context';
  }
}

function mapSeverityToPriority(severity: string): ReviewPriority {
  const s = severity.trim().toLowerCase();
  if (s === 'critical' || s === 'high') return 'high';
  if (s === 'medium') return 'medium';
  return 'low';
}

function computeAge(dobStr: string): number {
  const dob = new Date(dobStr);
  if (Number.isNaN(dob.getTime())) return 0;
  const now = new Date();
  let age = now.getUTCFullYear() - dob.getUTCFullYear();
  const m = now.getUTCMonth() - dob.getUTCMonth();
  if (m < 0 || (m === 0 && now.getUTCDate() < dob.getUTCDate())) age -= 1;
  return Math.max(0, age);
}

function extractFacilityFromFilename(filename: string): string {
  const withoutExt = filename.replace(/\.[^.]+$/, '');
  const parts = withoutExt.split('_');
  if (parts.length >= 3) {
    return parts
      .slice(1, -1)
      .join(' ')
      .replace(/\b\w/g, (c) => c.toUpperCase());
  }
  return 'Backend Clinical Record';
}

function mapBackendSummaryToBundle(summary: BackendPatientUnifiedSummaryResponse) {
  const pid = summary.patient.patient_id;
  const missingDomains: string[] = [];
  if (summary.counts.allergies === 0) missingDomains.push('Allergy history');
  if (summary.counts.labs === 0) missingDomains.push('Recent labs');
  if (summary.counts.medications === 0) missingDomains.push('Medications');

  const completeness = Math.max(
    45,
    Math.min(
      100,
      Math.round(
        ((summary.counts.documents > 0 ? 1 : 0) +
          (summary.counts.medications > 0 ? 1 : 0) +
          (summary.counts.labs > 0 ? 1 : 0) +
          (summary.counts.diagnoses > 0 ? 1 : 0) +
          (summary.counts.allergies > 0 ? 1 : 0)) *
          20
      )
    )
  );

  const patient: Patient = {
    id: pid,
    name: summary.patient.full_name,
    mrn: pid,
    dob: summary.patient.date_of_birth,
    age: computeAge(summary.patient.date_of_birth),
    sex: summary.patient.gender.toLowerCase() === 'female' ? 'Female' : 'Male',
    primaryFacility: 'Multi-Provider FastAPI Corpus',
    bloodGroup: 'Synthetic',
    completenessScore: completeness,
    missingDomains,
    summaryHeadline:
      summary.counts.findings > 0
        ? `${summary.counts.findings} review item(s) across ${summary.counts.documents} document(s)`
        : `${summary.counts.documents} document(s) reviewed — no conflicts flagged`,
    lastUpdated:
      summary.timeline[summary.timeline.length - 1]?.event_date ??
      summary.patient.created_at.slice(0, 10),
    portalConsentEnabled: true,
  };

  // Group clinical record summaries and evidence excerpts per document_id so Evidence Viewer highlights work
  const linesByDoc = new Map<string, string[]>();
  const addDocLine = (docId: string, line: string) => {
    const arr = linesByDoc.get(docId) ?? [];
    if (!arr.includes(line)) arr.push(line);
    linesByDoc.set(docId, arr);
  };

  for (const item of summary.timeline) {
    if (item.record_type !== 'document') {
      addDocLine(item.document_id, item.summary);
    }
  }
  for (const f of summary.findings) {
    for (const ev of f.evidence) {
      addDocLine(ev.document_id, ev.excerpt);
    }
  }

  const docTitleMap = new Map<string, string>();
  const documents: ClinicalDocument[] = [];
  const facts: ClinicalFact[] = [];
  const evolutionChanges: EvolutionChangeItem[] = [];

  for (const item of summary.timeline) {
    if (item.record_type === 'document') {
      const filename = String(item.details.original_filename ?? item.title);
      const docTypeLabel = mapBackendDocTypeToFrontend(item.document_type);
      const statusRaw = String(item.details.processing_status ?? 'completed');
      const procStatus =
        statusRaw === 'failed'
          ? 'failed'
          : statusRaw === 'processing'
          ? 'processing'
          : statusRaw === 'pending'
          ? 'queued'
          : 'completed';
      const docLines = linesByDoc.get(item.document_id) ?? [item.summary];
      const rawText = docLines.join('\n');

      docTitleMap.set(item.document_id, filename);
      documents.push({
        id: item.document_id,
        patientId: pid,
        title: filename,
        documentType: docTypeLabel,
        date: item.event_date,
        facility: extractFacilityFromFilename(filename),
        author: 'Backend Ingested Record',
        language: 'English',
        versionStatus: 'original',
        versionLabel: 'FastAPI Record',
        processingStatus: procStatus,
        ocrConfidence: 0.96,
        pageCount: 1,
        pages: [
          {
            pageNumber: 1,
            sectionTitle: `${docTypeLabel} (${item.document_id})`,
            rawText,
            highlights: docLines.map((line, idx) => ({
              id: `hl-${item.document_id}-${idx}`,
              text: line,
            })),
          },
        ],
      });
      continue;
    }

    const factId = `${item.record_type}:${item.record_id}`;
    let category: FactCategory = 'condition';
    let rawWording = item.title;
    let normalizedTerm = item.title;
    let value = item.summary;
    let unit: string | undefined;
    let normalizedValue: string | undefined;
    let normalizedUnit: string | undefined;
    let referenceRange: string | undefined;
    let temporalContext: TemporalContext = 'current';
    let diagnosticContext: DiagnosticContext = 'confirmed';
    let codeSystem = 'FastAPI Normalization';

    if (item.record_type === 'medication') {
      category = 'medication';
      const d = item.details;
      rawWording = String(d.drug_name ?? item.title);
      normalizedTerm = d.normalized_name ? String(d.normalized_name) : `${rawWording} (unrecognised)`;
      const dose = d.dose_value != null && d.dose_unit ? `${d.dose_value} ${d.dose_unit}` : 'dose missing';
      value = `${dose}${d.frequency ? ` · ${String(d.frequency)}` : ''}`;
      codeSystem = d.normalized_name ? 'Canonical Drug Master' : 'Unrecognised';
    } else if (item.record_type === 'lab_result') {
      category = 'lab';
      const d = item.details;
      rawWording = String(d.test_name ?? item.title);
      normalizedTerm = rawWording;
      value = String(d.value ?? '');
      unit = d.unit ? String(d.unit) : undefined;
      normalizedValue = d.normalized_value != null ? String(d.normalized_value) : undefined;
      normalizedUnit = d.normalized_unit ? String(d.normalized_unit) : undefined;
      if (d.reference_low != null && d.reference_high != null) {
        referenceRange = `${d.reference_low}–${d.reference_high} ${unit ?? ''}`.trim();
      }
      codeSystem = 'Standardized Lab Unit';
    } else if (item.record_type === 'diagnosis') {
      category = 'condition';
      const d = item.details;
      const diagStatus = String(d.status ?? 'active');
      rawWording = String(d.name ?? item.title);
      normalizedTerm = rawWording;
      value = diagStatus;
      if (diagStatus === 'revised') {
        diagnosticContext = 'revised';
      } else if (diagStatus === 'resolved') {
        diagnosticContext = 'historical';
        temporalContext = 'completed';
      }
    } else if (item.record_type === 'allergy') {
      category = 'allergy';
      const d = item.details;
      rawWording = String(d.substance ?? item.title);
      normalizedTerm = rawWording;
      value = d.reaction ? `${String(d.reaction)} (${String(d.severity ?? '')})` : String(d.severity ?? '');
      codeSystem = 'Allergy Registry';
    }

    facts.push({
      id: factId,
      patientId: pid,
      category,
      rawWording,
      normalizedTerm,
      codeSystem,
      value,
      unit,
      normalizedValue,
      normalizedUnit,
      referenceRange,
      date: item.event_date,
      documentId: item.document_id,
      pageNumber: 1,
      sourceExcerpt: item.summary,
      temporalContext,
      diagnosticContext,
      extractionStatus: item.findings.length > 0 ? 'requires_review' : 'extracted',
      confidenceScore: item.findings.some((f) => f.finding_type === 'unrecognised_item') ? 0.25 : 0.95,
      confidenceRationale:
        item.findings.length > 0
          ? `${item.findings.length} finding(s) linked via backend evidence.`
          : 'Persisted from FastAPI clinical database.',
    });

    evolutionChanges.push({
      id: `evo-${item.event_id}`,
      patientId: pid,
      date: item.event_date,
      changeType: item.findings.length > 0 ? 'flagged' : 'added',
      title: item.title,
      afterText: item.summary,
      documentId: item.document_id,
      pageNumber: 1,
    });
  }

  const alerts: ClinicalAlert[] = summary.findings.map((finding: BackendFinding) => {
    const plain = finding.plain_language_explanation;
    const sourceLabel = finding.reference_source ?? 'internal table';
    return {
      id: `finding-${finding.id}`,
      patientId: finding.patient_id,
      type: mapFindingTypeToAlertType(finding.finding_type),
      title: `${finding.finding_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())} (${finding.severity})`,
      summary: plain?.text ?? finding.explanation,
      whyFlagged: finding.explanation,
      reviewPriority: mapSeverityToPriority(finding.severity),
      reviewStatus: 'open',
      relatedFactIds: finding.evidence.map((ev) => `${ev.record_type}:${ev.record_id}`),
      evidenceRefs: finding.evidence.map((ev) => ({
        documentId: ev.document_id,
        documentTitle: docTitleMap.get(ev.document_id) ?? ev.document_id,
        pageNumber: 1,
        excerpt: ev.excerpt,
        roleLabel: `${ev.record_type.replace('_', ' ')} #${ev.record_id}`,
      })),
      confidenceScore: finding.confidence,
      uncertaintyExplanation: plain
        ? `${plain.label} (Reference source: ${sourceLabel})`
        : `Needs clinician review — not a diagnosis. (Reference source: ${sourceLabel})`,
      suggestedVerification: `Review referenced ${finding.evidence.length} source record(s) with qualified clinician judgement.`,
    };
  });

  const followUps: FollowUpItem[] = summary.findings
    .filter((f) => f.finding_type === 'missing_info')
    .map((f) => {
      const ev = f.evidence[0];
      return {
        id: `fu-${f.id}`,
        patientId: f.patient_id,
        orderedItem: f.explanation,
        orderedDate: patient.lastUpdated,
        sourceDocId: ev?.document_id ?? documents[0]?.id ?? '',
        pageNumber: 1,
        sourceExcerpt: ev?.excerpt ?? f.explanation,
        expectedWindow: 'Before continuing therapy',
        status: 'no_result_found_in_records_reviewed',
        relatedAlertId: `finding-${f.id}`,
      };
    });

  const auditEvents: AuditEvent[] = [
    {
      id: `aud-load-${pid}`,
      patientId: pid,
      timestamp: summary.patient.created_at.slice(0, 16).replace('T', ' '),
      actor: 'FastAPI Conflict Engine',
      eventType: 're_evaluation',
      summary: `Evaluated ${summary.counts.documents} documents (${summary.counts.findings} finding(s))`,
      details: summary.clinical_safety_notice,
    },
  ];

  return {
    patient,
    documents,
    facts,
    alerts,
    evolutionChanges,
    followUps,
    auditEvents,
  };
}

function mapEvaluationToBenchmarks(report: BackendEvaluationReportResponse): BenchmarkMetricItem[] {
  const items: BenchmarkMetricItem[] = [
    {
      id: 'bm-conf-r',
      name: 'Planted Conflict Recall',
      valueLabel: `${(report.overall_recall * 100).toFixed(1)}%`,
      numericValue: Number((report.overall_recall * 100).toFixed(1)),
      unit: '%',
      targetLabel: 'Target: 100% on planted set',
      datasetScope: `${report.patients_evaluated} synthetic patients · ${report.total_detected}/${report.total_planted} detected`,
      notes: `Live FastAPI evaluation against ground_truth.json (missed: ${report.total_missed}).`,
      isSyntheticBenchmark: true,
    },
    {
      id: 'bm-ext-p',
      name: 'Overall Precision (vs planted)',
      valueLabel: `${(report.overall_precision * 100).toFixed(1)}%`,
      numericValue: Number((report.overall_precision * 100).toFixed(1)),
      unit: '%',
      targetLabel: 'Minimize false alarms',
      datasetScope: `${report.total_false_alarms} extra flag(s) vs 7 planted conflicts`,
      notes: 'Includes additional missing-context flags (e.g. unrecorded NKDA) surfaced by rules.',
      isSyntheticBenchmark: true,
    },
    {
      id: 'bm-evid',
      name: 'Overall F1 Score',
      valueLabel: `${(report.overall_f1_score * 100).toFixed(1)}%`,
      numericValue: Number((report.overall_f1_score * 100).toFixed(1)),
      unit: '%',
      targetLabel: 'Balanced P/R score',
      datasetScope: 'All FindingType categories',
      notes: `Evaluated at ${report.evaluated_at.slice(0, 19).replace('T', ' ')} UTC.`,
      isSyntheticBenchmark: true,
    },
    {
      id: 'bm-lat',
      name: 'Normal-Variation Control Pass Rate',
      valueLabel:
        report.normal_variation_results.length > 0
          ? `${report.normal_variation_results.filter((r) => r.passed).length}/${report.normal_variation_results.length} pass`
          : 'N/A',
      numericValue:
        report.normal_variation_results.length > 0
          ? Math.round(
              (report.normal_variation_results.filter((r) => r.passed).length /
                report.normal_variation_results.length) *
                100
            )
          : 100,
      unit: '%',
      targetLabel: '0 false flags on normal controls',
      datasetScope: `${report.normal_variation_results.length} normal-variation control patients`,
      notes: 'Verifies mild clinically explained labs and dose titrations are not over-flagged.',
      isSyntheticBenchmark: true,
    },
  ];

  for (const tm of report.per_type) {
    items.push({
      id: `bm-type-${tm.finding_type}`,
      name: `Rule: ${tm.finding_type.replace(/_/g, ' ')}`,
      valueLabel: `R ${(tm.recall * 100).toFixed(0)}% · P ${(tm.precision * 100).toFixed(0)}%`,
      numericValue: Number((tm.recall * 100).toFixed(1)),
      unit: '%',
      targetLabel: `TP=${tm.true_positives} FP=${tm.false_positives} FN=${tm.false_negatives}`,
      datasetScope: `F1 ${(tm.f1_score * 100).toFixed(1)}%`,
      notes: `Per-type precision and recall measured live by /api/v1/evaluation/report.`,
      isSyntheticBenchmark: true,
    });
  }

  return items;
}

class MediTraceBackendAdapter implements MediTraceDataAdapter {
  readonly modeLabel = 'Simulated Local Synthetic Fixtures (Fallback)';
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

  async loadLiveSnapshot(): Promise<LiveSnapshotLoadResult> {
    try {
      const [health, patientList, evalReport, refCoverage] = await Promise.all([
        backendApi.getHealth(),
        backendApi.listPatients(0, 100),
        backendApi.getEvaluationReport(false).catch(() => null),
        backendApi.getReferenceCoverage(),
      ]);

      if (patientList.patients.length === 0) {
        throw new Error('Backend returned 0 patients.');
      }

      const settled = await Promise.allSettled(
        patientList.patients.map((p) => backendApi.getPatientSummary(p.patient_id, 'asc', false))
      );
      const summaries = settled
        .filter((r): r is PromiseFulfilledResult<BackendPatientUnifiedSummaryResponse> => r.status === 'fulfilled')
        .map((r) => r.value);

      if (summaries.length === 0) {
        throw new Error('Backend failed to load patient summaries.');
      }

      const patients: Patient[] = [];
      const documents: ClinicalDocument[] = [];
      const facts: ClinicalFact[] = [];
      const alerts: ClinicalAlert[] = [];
      const evolutionChanges: EvolutionChangeItem[] = [];
      const followUps: FollowUpItem[] = [];
      const auditEvents: AuditEvent[] = [];

      for (const s of summaries) {
        const mapped = mapBackendSummaryToBundle(s);
        patients.push(mapped.patient);
        documents.push(...mapped.documents);
        facts.push(...mapped.facts);
        alerts.push(...mapped.alerts);
        evolutionChanges.push(...mapped.evolutionChanges);
        followUps.push(...mapped.followUps);
        auditEvents.push(...mapped.auditEvents);
      }

      const snapshot: MediTraceSnapshot = {
        patients,
        documents,
        facts,
        imagingReports: [],
        alerts,
        followUps,
        identityWarnings: [],
        evolutionChanges,
        auditEvents,
        knowledgeRefs: structuredClone(SYNTHETIC_KNOWLEDGE_REFS),
        consentRules: structuredClone(SYNTHETIC_CONSENT_RULES),
        benchmarks: evalReport ? mapEvaluationToBenchmarks(evalReport) : structuredClone(SYNTHETIC_BENCHMARKS),
        goldenBayScenario: structuredClone(GOLDEN_BAY_SCENARIO),
        nearMissScenario: structuredClone(NEAR_MISS_SCENARIO),
        detectiveCases: structuredClone(DETECTIVE_CASES),
      };

      return {
        snapshot,
        isLiveBackend: true,
        modeLabel: `Connected to ${health.app_name} v${health.version} (${backendApi.getBaseLabel()})`,
        evaluationReport: evalReport,
        referenceCoverage: refCoverage,
      };
    } catch {
      return {
        snapshot: this.loadInitialSnapshot(),
        isLiveBackend: false,
        modeLabel: 'Offline Synthetic Fixtures (Backend unreachable)',
        evaluationReport: null,
        referenceCoverage: null,
      };
    }
  }

  async fetchPatientBundle(patientId: string) {
    try {
      const summary = await backendApi.getPatientSummary(patientId, 'asc', true);
      return mapBackendSummaryToBundle(summary);
    } catch {
      const summary = await backendApi.getPatientSummary(patientId, 'asc', false);
      return mapBackendSummaryToBundle(summary);
    }
  }

  async uploadLiveDocument(input: UploadDocumentInput) {
    const text =
      input.sampleContent?.trim() ||
      `Clinical document ${input.fileName} (${input.documentType})`;
    const ingest = await backendApi.ingestDocument(input.patientId, {
      document_type: mapFrontendDocTypeToBackend(input.documentType),
      document_text: text,
      original_filename: input.fileName,
    });
    const bundle = await this.fetchPatientBundle(input.patientId);
    return { ingest, bundle };
  }

  async reanalyzeLivePatient(patientId: string) {
    const res = await backendApi.analyzePatient(patientId);
    const bundle = await this.fetchPatientBundle(patientId);
    return { findingsCount: res.findings_count, bundle };
  }

  async fetchLiveBenchmarks(runAnalysis = true) {
    const report = await backendApi.getEvaluationReport(runAnalysis);
    return { benchmarks: mapEvaluationToBenchmarks(report), report };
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
    const expansions: Record<string, string[]> = {
      kidney: ['creatinine', 'ckd', 'egfr', 'renal', 'nephrology'],
      renal: ['creatinine', 'ckd', 'egfr', 'kidney'],
      allergy: ['penicillin', 'hives', 'urticaria', 'allergy'],
      blood: ['warfarin', 'inr', 'anticoagulation', 'ibuprofen'],
      diabetes: ['hba1c', 'diabetes', 'metformin', 'glucose'],
      thyroid: ['levothyroxine', 'synthroid', 'hypothyroidism'],
      potassium: ['potassium', 'lisinopril', 'klor-con'],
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
          matchReason: `Matched query terms: ${matchedTokens.slice(0, 4).join(', ')}`,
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
    const today = new Date().toISOString().slice(0, 10);
    const baseText =
      input.sampleContent?.trim() ||
      `Simulated extraction for ${input.fileName}. Rx: Ibuprofen 400 mg PRN.`;

    const doc: ClinicalDocument = {
      id: docId,
      patientId: input.patientId,
      title: input.fileName.replace(/\.[^.]+$/, '') || 'Uploaded Clinical Document',
      documentType: input.documentType,
      date: today,
      facility: 'Simulated Local Upload',
      author: 'Demo User',
      language: input.language,
      versionStatus: input.versionStatus,
      versionLabel: input.versionStatus === 'revised' ? 'v2 Revised (Demo)' : 'v1 Uploaded (Demo)',
      processingStatus: input.simulateFailure ? 'failed' : 'completed',
      ocrConfidence: input.simulateFailure ? 0.31 : 0.93,
      failureReason: input.simulateFailure
        ? 'Simulated OCR failure: low scan contrast / skewed page.'
        : undefined,
      pageCount: 1,
      pages: [
        {
          pageNumber: 1,
          sectionTitle: 'Simulated Document Page 1',
          rawText: baseText,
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
      confidenceRationale: 'Simulated frontend fallback upload.',
    };

    return { document: doc, extractedFacts: [extractedFact], newAlerts: [] };
  }
}

export const mediTraceAdapter: MediTraceDataAdapter = new MediTraceBackendAdapter();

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
