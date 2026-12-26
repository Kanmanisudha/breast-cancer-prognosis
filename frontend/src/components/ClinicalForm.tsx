import { useRef, useState } from 'react'
import { AlertCircle, Download, FileSpreadsheet, FlaskConical, Upload } from 'lucide-react'
import { SYNTHETIC_CSV_URL } from '../api'
import type { ClinicalInput, ModelMetadataResponse, Sex, Stage } from '../types'

interface ClinicalFormProps {
  metadata: ModelMetadataResponse | null
  loading: boolean
  error: string | null
  storageMode: 'firestore' | 'local_json' | null
  onSubmitSynthetic: (clinical: ClinicalInput, caseLabel: string, saveToHistory: boolean) => void
  onSubmitCsv: (
    clinical: ClinicalInput,
    file: File,
    confirmScale: boolean,
    caseLabel: string,
    saveToHistory: boolean,
  ) => void
}

export function ClinicalForm({
  metadata,
  loading,
  error,
  storageMode,
  onSubmitSynthetic,
  onSubmitCsv,
}: ClinicalFormProps) {
  const [source, setSource] = useState<'synthetic' | 'csv'>('synthetic')
  const [caseLabel, setCaseLabel] = useState('DEMO-001')
  const [age, setAge] = useState('58')
  const [sex, setSex] = useState<Sex>('FEMALE')
  const [stage, setStage] = useState<Stage>('II')
  const [file, setFile] = useState<File | null>(null)
  const [confirmScale, setConfirmScale] = useState(false)
  const [saveToHistory, setSaveToHistory] = useState(true)
  const [dragActive, setDragActive] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const minAge = metadata?.age_range?.[0] ?? 26
  const maxAge = metadata?.age_range?.[1] ?? 90
  const stageOptions = metadata?.stage_values ?? ['I', 'II', 'III', 'IV', 'UNKNOWN']

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault()
    setLocalError(null)
    const parsedAge = Number(age)
    if (!Number.isFinite(parsedAge) || parsedAge < minAge || parsedAge > maxAge) {
      setLocalError(`Age must be between ${minAge} and ${maxAge} years (training range).`)
      return
    }
    const clinical: ClinicalInput = { age_years: parsedAge, sex, stage }

    if (source === 'csv') {
      if (!file) {
        setLocalError('Select a single-sample gene expression CSV file.')
        return
      }
      if (!confirmScale) {
        setLocalError('Confirm the expression normalization scale before running assessment.')
        return
      }
      onSubmitCsv(clinical, file, confirmScale, caseLabel, saveToHistory)
      return
    }
    onSubmitSynthetic(clinical, caseLabel, saveToHistory)
  }

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault()
    setDragActive(false)
    const dropped = event.dataTransfer.files?.[0]
    if (dropped) {
      setFile(dropped)
      setLocalError(null)
    }
  }

  const activeError = localError || error

  return (
    <section className="card" aria-labelledby="intake-heading">
      <div className="card-header">
        <div>
          <h2 id="intake-heading" className="card-title">
            Assessment Input
          </h2>
          <p className="card-caption">Non-identifying research profile &amp; expression vector</p>
        </div>
        <a
          href={SYNTHETIC_CSV_URL}
          className="btn btn-ghost"
          download="synthetic_expression.csv"
          id="download-sample-csv"
          title="Download synthetic example CSV"
        >
          <Download size={14} />
          Sample CSV
        </a>
      </div>

      <form onSubmit={handleSubmit} className="form-stack" noValidate>
        <div className="field-group">
          <label htmlFor="case-label-input" className="field-label">
            <span>Research tag</span>
            <span className="field-hint">No names, MRN, or DOB</span>
          </label>
          <input
            id="case-label-input"
            className="input mono"
            type="text"
            maxLength={64}
            placeholder="e.g. DEMO-001"
            value={caseLabel}
            onChange={(e) => setCaseLabel(e.target.value)}
          />
        </div>

        <div className="field-group">
          <span className="field-label">Expression source</span>
          <div className="segmented" role="tablist" aria-label="Expression data source">
            <button
              id="source-synthetic-btn"
              type="button"
              role="tab"
              aria-selected={source === 'synthetic'}
              className={`segmented-btn ${source === 'synthetic' ? 'active' : ''}`}
              onClick={() => {
                setSource('synthetic')
                setLocalError(null)
              }}
            >
              Synthetic example
            </button>
            <button
              id="source-csv-btn"
              type="button"
              role="tab"
              aria-selected={source === 'csv'}
              className={`segmented-btn ${source === 'csv' ? 'active' : ''}`}
              onClick={() => {
                setSource('csv')
                setLocalError(null)
              }}
            >
              Upload CSV
            </button>
          </div>
          {source === 'synthetic' ? (
            <span className="field-hint">
              Uses training-median gene expression across all {metadata?.required_genes.length ?? 100} selected genes.
            </span>
          ) : (
            <div className="form-stack" style={{ gap: '10px', marginTop: '4px' }}>
              <div
                id="csv-dropzone"
                className={`dropzone ${dragActive ? 'active' : ''}`}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault()
                  setDragActive(true)
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={handleDrop}
              >
                <input
                  ref={fileInputRef}
                  id="csv-file-input"
                  type="file"
                  accept=".csv,text/csv"
                  hidden
                  onChange={(e) => {
                    const picked = e.target.files?.[0] ?? null
                    setFile(picked)
                    setLocalError(null)
                  }}
                />
                {file ? <FileSpreadsheet size={22} color="#0F766E" /> : <Upload size={22} color="#6C817C" />}
                <span className="dropzone-title">{file ? file.name : 'Choose or drop expression CSV'}</span>
                <span className="dropzone-sub">
                  Columns: <span className="mono">gene_id,expression</span> (max 2 MB, processed in memory)
                </span>
              </div>

              <label className="checkbox-row" htmlFor="confirm-scale-checkbox">
                <input
                  id="confirm-scale-checkbox"
                  type="checkbox"
                  checked={confirmScale}
                  onChange={(e) => setConfirmScale(e.target.checked)}
                />
                <span>
                  I confirm these values use UCSC Xena HiSeqV2 <span className="mono">log2(RSEM + 1)</span> normalization.
                </span>
              </label>

              {metadata && (
                <details className="details-toggle">
                  <summary>View {metadata.required_genes.length} required gene symbols</summary>
                  <div className="gene-grid">
                    {metadata.required_genes.slice(0, 24).map((gene) => (
                      <span key={gene} className="gene-chip">
                        {gene}
                      </span>
                    ))}
                    <span className="gene-chip">+{metadata.required_genes.length - 24} more</span>
                  </div>
                </details>
              )}
            </div>
          )}
        </div>

        <div className="divider" />

        <div className="field-group">
          <span className="field-label">Clinical covariates</span>
          <div className="field-row">
            <div className="field-group">
              <label htmlFor="age-input" className="field-hint">
                Age ({minAge}–{maxAge})
              </label>
              <input
                id="age-input"
                className="input tnum"
                type="number"
                min={minAge}
                max={maxAge}
                step={1}
                value={age}
                onChange={(e) => setAge(e.target.value)}
              />
            </div>

            <div className="field-group">
              <label htmlFor="sex-select" className="field-hint">
                Recorded sex
              </label>
              <select id="sex-select" className="select" value={sex} onChange={(e) => setSex(e.target.value as Sex)}>
                <option value="FEMALE">Female</option>
                <option value="MALE">Male</option>
              </select>
            </div>

            <div className="field-group">
              <label htmlFor="stage-select" className="field-hint">
                Pathologic stage
              </label>
              <select
                id="stage-select"
                className="select"
                value={stage}
                onChange={(e) => setStage(e.target.value as Stage)}
              >
                {stageOptions.map((st) => (
                  <option key={st} value={st}>
                    {st === 'UNKNOWN' ? 'Unknown' : `Stage ${st}`}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <span className="field-hint">ER/PR/HER2 status and T/N substages are not yet included in model v1.</span>
        </div>

        <label className="checkbox-row" htmlFor="save-history-checkbox">
          <input
            id="save-history-checkbox"
            type="checkbox"
            checked={saveToHistory}
            onChange={(e) => setSaveToHistory(e.target.checked)}
          />
          <span>
            Save summary to {storageMode === 'firestore' ? 'Firestore' : 'local demo'} history (raw CSV is never stored).
          </span>
        </label>

        {activeError && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
            <span>{activeError}</span>
          </div>
        )}

        <button id="generate-assessment-btn" type="submit" className="btn btn-primary btn-full" disabled={loading}>
          {loading ? (
            <>
              <span className="spinner" aria-hidden="true" />
              Running inference…
            </>
          ) : (
            <>
              <FlaskConical size={16} />
              Generate Pre-Clinical Assessment
            </>
          )}
        </button>
      </form>
    </section>
  )
}
