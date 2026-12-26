export type Sex = 'FEMALE' | 'MALE'
export type Stage = 'I' | 'II' | 'III' | 'IV' | 'UNKNOWN'

export interface ClinicalInput {
  age_years: number
  sex: Sex
  stage: Stage
}

export interface HorizonPoint {
  days: number
  years: number
  pfi_event_risk: number
  pfi_free_probability: number
}

export interface CurvePoint {
  days: number
  pfi_free_probability: number
}

export interface FactorContribution {
  feature: string
  contribution: number
}

export interface Explanation {
  reference: string
  log_relative_hazard: number
  factors: FactorContribution[]
  other_contribution: number
}

export interface PredictionResponse {
  assessment_id: string | null
  saved: boolean
  storage_backend: string
  created_at: string
  case_label: string | null
  source: string
  clinical: ClinicalInput
  status: string
  package_version: string
  model_sha256: string
  endpoint: string
  horizons: HorizonPoint[]
  curve: CurvePoint[]
  explanation: Explanation
  quality_notes: string[]
  safety_warnings: string[]
}

export interface AssessmentRecord {
  assessment_id: string
  owner_uid: string
  owner_email: string
  created_at: string
  case_label: string | null
  source: string
  clinical: ClinicalInput
  horizons: HorizonPoint[]
  log_relative_hazard: number
  factors: FactorContribution[]
  quality_notes: string[]
  safety_warnings: string[]
  package_version: string
  model_sha256: string
  endpoint: string
}

export interface HealthResponse {
  status: 'ok'
  app_version: string
  model_version: string
  model_sha256: string
  auth_mode: 'firebase' | 'demo_local'
  storage_mode: 'firestore' | 'local_json'
  investigational_only: boolean
}

export interface ModelMetricRow {
  name: string
  c_index: number
  ci_low: number
  ci_high: number
  brier_3y: number
  brier_5y: number
}

export interface ModelMetadataResponse {
  package_version: string
  model: string
  model_sha256: string
  endpoint: string
  time_unit: string
  status: string
  expression_scale: string
  required_genes: string[]
  age_range: number[]
  sex_values: Sex[]
  stage_values: Stage[]
  horizons_days: number[]
  training_patients: number
  training_events: number
  evaluation_note: string
  exploratory_metrics: {
    cohort: string
    split: string
    note: string
    models: ModelMetricRow[]
    paired_diff_combined_minus_clinical: {
      delta_c_index: number
      ci_low: number
      ci_high: number
    }
  }
  limitations: string[]
}
