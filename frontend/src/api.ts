import { getIdToken } from './firebase'
import type {
  AssessmentRecord,
  ClinicalInput,
  HealthResponse,
  ModelMetadataResponse,
  PredictionResponse,
} from './types'

const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1'

async function authHeaders(extra?: Record<string, string>): Promise<Record<string, string>> {
  const token = await getIdToken()
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  }
}

async function parseError(resp: Response): Promise<string> {
  try {
    const data = await resp.json()
    if (typeof data?.detail === 'string') return data.detail
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) return data.detail[0].msg
  } catch {
    // ignore JSON error
  }
  return `Request failed (${resp.status})`
}

export async function fetchHealth(): Promise<HealthResponse> {
  const resp = await fetch(`${BASE_URL}/health`)
  if (!resp.ok) throw new Error(await parseError(resp))
  return resp.json()
}

export async function fetchModelMetadata(): Promise<ModelMetadataResponse> {
  const resp = await fetch(`${BASE_URL}/model/metadata`)
  if (!resp.ok) throw new Error(await parseError(resp))
  return resp.json()
}

export async function predictSynthetic(params: {
  clinical: ClinicalInput
  caseLabel: string
  saveToHistory: boolean
}): Promise<PredictionResponse> {
  const headers = await authHeaders({ 'Content-Type': 'application/json' })
  const resp = await fetch(`${BASE_URL}/predict`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      clinical: params.clinical,
      source: 'synthetic',
      case_label: params.caseLabel || null,
      save_to_history: params.saveToHistory,
    }),
  })
  if (!resp.ok) throw new Error(await parseError(resp))
  return resp.json()
}

export async function predictCsv(params: {
  clinical: ClinicalInput
  file: File
  confirmScale: boolean
  caseLabel: string
  saveToHistory: boolean
}): Promise<PredictionResponse> {
  const form = new FormData()
  form.append('age_years', String(params.clinical.age_years))
  form.append('sex', params.clinical.sex)
  form.append('stage', params.clinical.stage)
  form.append('confirm_scale', String(params.confirmScale))
  form.append('save_to_history', String(params.saveToHistory))
  if (params.caseLabel.trim()) form.append('case_label', params.caseLabel.trim())
  form.append('file', params.file)

  const headers = await authHeaders()
  const resp = await fetch(`${BASE_URL}/predict/csv`, {
    method: 'POST',
    headers,
    body: form,
  })
  if (!resp.ok) throw new Error(await parseError(resp))
  return resp.json()
}

export async function downloadPdfReport(prediction: PredictionResponse): Promise<Blob> {
  const headers = await authHeaders({ 'Content-Type': 'application/json' })
  const resp = await fetch(`${BASE_URL}/report/pdf`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      clinical: prediction.clinical,
      source: prediction.source === 'csv_upload' ? 'Uploaded expression CSV' : 'Synthetic example',
      case_label: prediction.case_label,
      prediction,
    }),
  })
  if (!resp.ok) throw new Error(await parseError(resp))
  return resp.blob()
}

export async function fetchAssessments(): Promise<AssessmentRecord[]> {
  const headers = await authHeaders()
  const resp = await fetch(`${BASE_URL}/assessments`, { headers })
  if (!resp.ok) throw new Error(await parseError(resp))
  return resp.json()
}

export async function deleteAssessment(assessmentId: string): Promise<void> {
  const headers = await authHeaders()
  const resp = await fetch(`${BASE_URL}/assessments/${encodeURIComponent(assessmentId)}`, {
    method: 'DELETE',
    headers,
  })
  if (!resp.ok) throw new Error(await parseError(resp))
}

export const SYNTHETIC_CSV_URL = `${BASE_URL}/examples/synthetic.csv`
