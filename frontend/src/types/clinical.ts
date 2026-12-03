export type DocumentLanguage = 'English' | 'Spanish' | 'Hindi' | 'French';

export type DocumentVersionStatus = 'original' | 'revised' | 'duplicate' | 'superseded';

export type DocumentProcessingStatus = 'queued' | 'processing' | 'completed' | 'failed';

export type FactCategory =
  | 'condition'
  | 'medication'
  | 'allergy'
  | 'lab'
  | 'imaging'
  | 'procedure'
  | 'followup';

export type TemporalContext =
  | 'current'
  | 'historical'
  | 'discontinued'
  | 'planned'
  | 'completed';

export type DiagnosticContext =
  | 'confirmed'
  | 'suspected'
  | 'revised'
  | 'ruled_out'
  | 'family_history'
  | 'negated'
  | 'historical'
  | 'not_applicable';

export type ExtractionStatus =
  | 'extracted'
  | 'uncertain'
  | 'corrected'
  | 'requires_review';

export type AlertType =
  | 'allergy_conflict'
  | 'drug_interaction'
  | 'medication_discrepancy'
  | 'lab_unit_mismatch'
  | 'lab_trend_anomaly'
  | 'missing_followup'
  | 'duplicate_record'
  | 'outdated_prescription'
  | 'identity_mismatch'
  | 'data_gap'
  | 'diagnostic_context';

export type ReviewPriority = 'high' | 'medium' | 'low';

export type ReviewStatus = 'open' | 'confirmed' | 'false_positive' | 'intentional' | 'resolved';

export interface DocumentHighlightSpan {
  id: string;
  text: string;
  factId?: string;
  alertId?: string;
}

export interface DocumentPage {
  pageNumber: number;
  sectionTitle: string;
  rawText: string;
  originalLanguageText?: string;
  translatedEnglishText?: string;
  highlights: DocumentHighlightSpan[];
}

export interface ClinicalDocument {
  id: string;
  patientId: string;
  title: string;
  documentType: 'Discharge Summary' | 'Lab Report' | 'Clinic Note' | 'Imaging Report' | 'Medication List' | 'Referral Scan';
  date: string;
  facility: string;
  author: string;
  language: DocumentLanguage;
  versionStatus: DocumentVersionStatus;
  versionLabel: string;
  supersedesDocId?: string;
  duplicateOfDocId?: string;
  processingStatus: DocumentProcessingStatus;
  ocrConfidence: number;
  failureReason?: string;
  pageCount: number;
  pages: DocumentPage[];
}

export interface ClinicalFact {
  id: string;
  patientId: string;
  category: FactCategory;
  rawWording: string;
  normalizedTerm: string;
  codeSystem: string;
  value: string;
  unit?: string;
  normalizedValue?: string;
  normalizedUnit?: string;
  referenceRange?: string;
  date: string;
  documentId: string;
  pageNumber: number;
  sourceExcerpt: string;
  temporalContext: TemporalContext;
  diagnosticContext: DiagnosticContext;
  extractionStatus: ExtractionStatus;
  confidenceScore: number;
  confidenceRationale: string;
  correctedValue?: string;
  correctedBy?: string;
  correctedAt?: string;
  correctionReason?: string;
}

export interface ImagingReport {
  id: string;
  patientId: string;
  documentId: string;
  pageNumber: number;
  modality: 'X-Ray' | 'CT' | 'MRI';
  studyTitle: string;
  studyDate: string;
  findings: string[];
  impression: string;
  recommendedFollowUp?: string;
  followUpStatus: 'no_result_found_in_records_reviewed' | 'completed_in_records' | 'not_required';
}

export interface EvidenceReference {
  documentId: string;
  documentTitle: string;
  pageNumber: number;
  excerpt: string;
  roleLabel: string;
}

export interface ClinicalAlert {
  id: string;
  patientId: string;
  type: AlertType;
  title: string;
  summary: string;
  whyFlagged: string;
  reviewPriority: ReviewPriority;
  reviewStatus: ReviewStatus;
  relatedFactIds: string[];
  evidenceRefs: EvidenceReference[];
  confidenceScore: number;
  uncertaintyExplanation: string;
  knowledgeRefId?: string;
  suggestedVerification: string;
  reviewedBy?: string;
  reviewedAt?: string;
  reviewNote?: string;
}

export interface FollowUpItem {
  id: string;
  patientId: string;
  orderedItem: string;
  orderedDate: string;
  sourceDocId: string;
  pageNumber: number;
  sourceExcerpt: string;
  expectedWindow: string;
  status: 'no_result_found_in_records_reviewed' | 'result_located' | 'reviewed_not_needed';
  relatedAlertId?: string;
}

export interface KnowledgeReference {
  id: string;
  ruleCode: string;
  title: string;
  category: string;
  summary: string;
  fixtureDisclaimer: string;
  isSyntheticFixture: true;
}

export interface IdentityMismatchWarning {
  id: string;
  patientId: string;
  documentId: string;
  documentTitle: string;
  expectedName: string;
  foundName: string;
  expectedDob: string;
  foundDob: string;
  expectedIdNumber: string;
  foundIdNumber: string;
  status: 'quarantined_pending_review' | 'verified_same_patient' | 'rejected_wrong_patient';
  resolvedBy?: string;
  resolvedAt?: string;
  resolutionNote?: string;
}

export interface AuditEvent {
  id: string;
  patientId: string;
  timestamp: string;
  actor: string;
  eventType:
    | 'review_decision'
    | 'fact_correction'
    | 'document_upload'
    | 'document_retry'
    | 're_evaluation'
    | 'identity_resolution'
    | 'handover_preview';
  summary: string;
  details: string;
  relatedEntityId?: string;
}

export interface EvolutionChangeItem {
  id: string;
  patientId: string;
  date: string;
  changeType: 'added' | 'modified' | 'discontinued' | 'superseded' | 'flagged';
  title: string;
  beforeText?: string;
  afterText: string;
  documentId: string;
  pageNumber: number;
}

export interface Patient {
  id: string;
  name: string;
  mrn: string;
  dob: string;
  age: number;
  sex: 'Female' | 'Male';
  primaryFacility: string;
  bloodGroup: string;
  completenessScore: number;
  missingDomains: string[];
  summaryHeadline: string;
  lastUpdated: string;
  portalConsentEnabled: boolean;
}

export interface NaturalLanguageSearchResult {
  fact: ClinicalFact;
  documentTitle: string;
  matchReason: string;
}

export interface GoldenBayHospitalOption {
  id: string;
  name: string;
  distanceKm: number;
  simulatedEtaMinutes: number;
  capabilities: string[];
  simulatedBedStatus: string;
}

export interface GoldenBayAmbulanceUpdate {
  step: number;
  etaMinutes: number;
  statusLabel: string;
  simulatedVitalsNote: string;
  timestampLabel: string;
}

export interface GoldenBayScenario {
  patientId: string;
  incidentLabel: string;
  locationLabel: string;
  emergencySummary: string;
  criticalAllergies: string[];
  activeHighRiskMeds: string[];
  openRecordFlags: string[];
  mockHospitals: GoldenBayHospitalOption[];
  ambulanceUpdates: GoldenBayAmbulanceUpdate[];
}

export interface NearMissStep {
  stepNumber: number;
  title: string;
  setting: string;
  whatHappensWithoutTrace: string;
  howMediTraceSurfacesIt: string;
  evidenceDocId: string;
  evidencePage: number;
  highlightedExcerpt: string;
}

export interface NearMissScenario {
  id: string;
  title: string;
  patientId: string;
  subtitle: string;
  disclaimer: string;
  steps: NearMissStep[];
}

export interface DetectiveCase {
  id: string;
  title: string;
  patientId: string;
  briefing: string;
  question: string;
  options: { id: string; label: string; isTarget: boolean; explanation: string }[];
  relatedAlertId: string;
}

export interface BenchmarkMetricItem {
  id: string;
  name: string;
  valueLabel: string;
  numericValue: number;
  unit: string;
  targetLabel: string;
  datasetScope: string;
  notes: string;
  isSyntheticBenchmark: true;
}

export interface ConsentRule {
  id: string;
  recipientRole: string;
  scope: string;
  granted: boolean;
  expiryLabel: string;
}
