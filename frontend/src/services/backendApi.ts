/**
 * Typed HTTP client for the MediTrace / Medical Record Intelligence FastAPI backend.
 */

export interface BackendHealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database: string;
  timestamp: string;
}

export interface BackendPatientSummary {
  id: number;
  patient_id: string;
  full_name: string;
  date_of_birth: string;
  gender: string;
  created_at: string;
  document_count: number;
}

export interface BackendPatientListResponse {
  total: number;
  skip: number;
  limit: number;
  patients: BackendPatientSummary[];
}

export interface BackendPatientCreateRequest {
  patient_id?: string;
  full_name: string;
  date_of_birth: string;
  gender: string;
}

export interface BackendPatientCreateResponse extends BackendPatientSummary {
  synthetic_only_notice: string;
}

export type BackendDocumentType =
  | 'prescription'
  | 'lab_report'
  | 'discharge_summary'
  | 'clinical_record'
  | 'imaging_report';

export type BackendProcessingStatus =
  | 'pending'
  | 'processing'
  | 'completed'
  | 'completed_no_report'
  | 'ocr_unavailable'
  | 'failed';

export type BackendFindingType =
  | 'allergy_conflict'
  | 'drug_interaction'
  | 'contradictory_diagnosis'
  | 'abnormal_lab'
  | 'missing_info'
  | 'duplicate'
  | 'unrecognised_item';

export interface BackendFindingEvidence {
  id: number;
  finding_id: number;
  document_id: string;
  record_type: string;
  record_id: number;
  excerpt: string;
}

export interface BackendPlainExplanation {
  text: string;
  label: string;
  ai_generated: boolean;
  is_diagnosis: boolean;
  provider: string;
  grounded_evidence_ids: number[];
}

export interface BackendFinding {
  id: number;
  patient_id: string;
  finding_type: BackendFindingType;
  severity: string;
  confidence: number;
  explanation: string;
  reference_source?: string;
  status: string;
  created_at: string;
  evidence: BackendFindingEvidence[];
  plain_language_explanation?: BackendPlainExplanation | null;
}

export interface BackendTimelineItem {
  event_id: string;
  event_date: string;
  record_type: 'document' | 'medication' | 'lab_result' | 'diagnosis' | 'allergy';
  record_id: number;
  document_id: string;
  document_type?: BackendDocumentType | null;
  title: string;
  summary: string;
  details: Record<string, unknown>;
  findings: BackendFinding[];
}

export interface BackendPatientUnifiedSummaryResponse {
  patient: BackendPatientSummary;
  sort_order: 'asc' | 'desc';
  explanations_included: boolean;
  clinical_safety_notice: string;
  counts: {
    documents: number;
    medications: number;
    labs: number;
    diagnoses: number;
    allergies: number;
    findings: number;
    timeline_items: number;
  };
  findings: BackendFinding[];
  timeline: BackendTimelineItem[];
}

export interface BackendDocumentIngestRequest {
  document_type: BackendDocumentType;
  document_text?: string;
  original_filename?: string;
  document_date?: string;
  file_base64?: string;
  mime_type?: string;
}

export interface BackendDocumentResponse {
  id: number;
  document_id: string;
  patient_id: string;
  document_type: BackendDocumentType;
  original_filename: string;
  upload_date: string;
  processing_status: BackendProcessingStatus;
  raw_text?: string | null;
  text_quality?: number | null;
  extractor_used?: string | null;
  extraction_notes?: string[];
  failure_reason?: string | null;
}

export interface BackendDocumentDetailResponse {
  document: BackendDocumentResponse;
  extracted: BackendDocumentIngestResponse['extracted'];
  findings_count: number;
  findings: BackendFinding[];
}

export interface BackendDocumentIngestResponse {
  document: BackendDocumentResponse;
  processing_status: BackendProcessingStatus;
  status_transitions: BackendProcessingStatus[];
  extracted: {
    medications: Array<{ record_id: number; source_excerpt: string; confidence: number; medication: Record<string, unknown> }>;
    labs: Array<{ record_id: number; source_excerpt: string; confidence: number; lab: Record<string, unknown> }>;
    diagnoses: Array<{ record_id: number; source_excerpt: string; confidence: number; diagnosis: Record<string, unknown> }>;
    allergies: Array<{ record_id: number; source_excerpt: string; confidence: number; allergy: Record<string, unknown> }>;
    extraction_notes: string[];
  };
  normalization: Record<string, number>;
  findings_count: number;
  findings: BackendFinding[];
}

export interface BackendPatientAnalysisResponse {
  patient_id: string;
  findings_count: number;
  findings_created: number;
  findings_removed: number;
  normalization: Record<string, number>;
  findings: BackendFinding[];
}

export interface BackendAnalyzeAllResponse {
  patients_analyzed: number;
  total_findings: number;
  total_created: number;
  total_removed: number;
}

export interface BackendEvaluationTypeMetric {
  finding_type: string;
  true_positives: number;
  false_positives: number;
  false_negatives: number;
  precision: number;
  recall: number;
  f1_score: number;
}

export interface BackendEvaluationReportResponse {
  evaluated_at: string;
  ground_truth_path: string;
  patients_evaluated: number;
  total_planted: number;
  total_detected: number;
  total_missed: number;
  total_false_alarms: number;
  overall_precision: number;
  overall_recall: number;
  overall_f1_score: number;
  normal_variation_results: Array<{
    patient_id: string;
    case_category: string;
    expected_findings: number;
    actual_findings: number;
    passed: boolean;
    description: string;
  }>;
  per_type: BackendEvaluationTypeMetric[];
}

export interface BackendReferenceCoverageResponse {
  all_sources: string[];
  warnings: string[];
  drugs: { count: number; sources: string[]; using_fallback: boolean };
  interactions: { count: number; sources: string[]; using_fallback: boolean };
  labs: { count: number; sources: string[]; using_fallback: boolean };
}

const API_BASE = ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '').trim().replace(/\/$/, '');

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { message?: string; detail?: string };
      detail = errBody.message || errBody.detail || detail;
    } catch {
      // Ignore JSON parse errors on error bodies
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export const backendApi = {
  getBaseLabel(): string {
    if (API_BASE) return API_BASE;
    if (import.meta.env.DEV) return 'Vite proxy -> http://127.0.0.1:8000';
    return typeof window !== 'undefined' ? window.location.origin : 'Same-origin /api';
  },

  getHealth(): Promise<BackendHealthResponse> {
    return requestJson<BackendHealthResponse>('/api/v1/health');
  },

  listPatients(skip = 0, limit = 100, search?: string): Promise<BackendPatientListResponse> {
    const params = new URLSearchParams({ skip: String(skip), limit: String(limit) });
    if (search && search.trim()) params.set('search', search.trim());
    return requestJson<BackendPatientListResponse>(`/api/v1/patients?${params.toString()}`);
  },

  createPatient(payload: BackendPatientCreateRequest): Promise<BackendPatientCreateResponse> {
    return requestJson<BackendPatientCreateResponse>('/api/v1/patients', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getPatientSummary(
    patientId: string,
    sortOrder: 'asc' | 'desc' = 'asc',
    includeExplanations = true
  ): Promise<BackendPatientUnifiedSummaryResponse> {
    const params = new URLSearchParams({
      sort_order: sortOrder,
      include_explanations: String(includeExplanations),
    });
    return requestJson<BackendPatientUnifiedSummaryResponse>(
      `/api/v1/patients/${encodeURIComponent(patientId)}/summary?${params.toString()}`
    );
  },

  ingestDocument(
    patientId: string,
    payload: BackendDocumentIngestRequest
  ): Promise<BackendDocumentIngestResponse> {
    return requestJson<BackendDocumentIngestResponse>(
      `/api/v1/patients/${encodeURIComponent(patientId)}/documents`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  },

  getDocumentDetail(
    patientId: string,
    documentId: string
  ): Promise<BackendDocumentDetailResponse> {
    return requestJson<BackendDocumentDetailResponse>(
      `/api/v1/patients/${encodeURIComponent(patientId)}/documents/${encodeURIComponent(documentId)}`
    );
  },

  analyzePatient(patientId: string): Promise<BackendPatientAnalysisResponse> {
    return requestJson<BackendPatientAnalysisResponse>(
      `/api/v1/patients/${encodeURIComponent(patientId)}/analyze`,
      { method: 'POST' }
    );
  },

  analyzeAllPatients(): Promise<BackendAnalyzeAllResponse> {
    return requestJson<BackendAnalyzeAllResponse>('/api/v1/analyze-all', { method: 'POST' });
  },

  getEvaluationReport(runAnalysis = false): Promise<BackendEvaluationReportResponse> {
    const params = new URLSearchParams({ run_analysis: String(runAnalysis) });
    return requestJson<BackendEvaluationReportResponse>(
      `/api/v1/evaluation/report?${params.toString()}`
    );
  },

  async getReferenceCoverage(): Promise<BackendReferenceCoverageResponse | null> {
    try {
      const spec = await requestJson<{ paths?: Record<string, unknown> }>('/openapi.json');
      if (!spec.paths || !('/api/v1/reference/coverage' in spec.paths)) {
        return null;
      }
      return await requestJson<BackendReferenceCoverageResponse>('/api/v1/reference/coverage');
    } catch {
      return null;
    }
  },
};
