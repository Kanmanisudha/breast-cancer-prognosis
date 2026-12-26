import { useState } from 'react'
import { Activity, AlertTriangle, CheckCircle2, FileDown, ShieldCheck } from 'lucide-react'
import { downloadPdfReport } from '../api'
import type { PredictionResponse } from '../types'
import { ContributionChart } from './ContributionChart'
import { SurvivalChart } from './SurvivalChart'

interface AssessmentResultProps {
  result: PredictionResponse | null
}

export function AssessmentResult({ result }: AssessmentResultProps) {
  const [downloading, setDownloading] = useState(false)
  const [pdfError, setPdfError] = useState<string | null>(null)

  if (!result) {
    return (
      <section className="card empty-panel" aria-live="polite">
        <div className="empty-icon">
          <Activity size={26} />
        </div>
        <h2 className="empty-title">Ready for pre-clinical assessment</h2>
        <p className="empty-desc">
          Submit a synthetic profile or upload a compatible <span className="mono">log2(RSEM + 1)</span> expression CSV to
          estimate 3-year and 5-year progression-free interval (PFI) probabilities and factor contributions.
        </p>
        <div className="stat-strip">
          <div className="stat-strip-item">
            <span className="stat-strip-val tnum">1,076</span>
            <span className="stat-strip-lbl">TCGA-BRCA patients</span>
          </div>
          <div className="stat-strip-item">
            <span className="stat-strip-val tnum">100</span>
            <span className="stat-strip-lbl">Model genes</span>
          </div>
          <div className="stat-strip-item">
            <span className="stat-strip-val tnum">0.723</span>
            <span className="stat-strip-lbl">Exploratory C-index</span>
          </div>
        </div>
      </section>
    )
  }

  const handleDownloadPdf = async () => {
    setDownloading(true)
    setPdfError(null)
    try {
      const blob = await downloadPdfReport(result)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      const tag = result.case_label ? `_${result.case_label.replace(/[^a-zA-Z0-9_-]/g, '')}` : ''
      link.download = `prognosis_preclinical${tag}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setPdfError(err instanceof Error ? err.message : 'Unable to generate PDF report.')
    } finally {
      setDownloading(false)
    }
  }

  const warnings = [...result.safety_warnings, ...result.quality_notes]

  return (
    <div className="results-stack" aria-live="polite">
      <div className="kpi-grid">
        {result.horizons.map((h) => (
          <div className="kpi-card" key={h.years}>
            <div className="kpi-label">{h.years}-year PFI event risk</div>
            <div className="kpi-value teal">{(h.pfi_event_risk * 100).toFixed(1)}%</div>
            <div className="kpi-sub tnum">PFI-free probability: {(h.pfi_free_probability * 100).toFixed(1)}%</div>
          </div>
        ))}
        <div className="kpi-card">
          <div className="kpi-label">Log relative hazard</div>
          <div className="kpi-value mono">
            {result.explanation.log_relative_hazard >= 0 ? '+' : ''}
            {result.explanation.log_relative_hazard.toFixed(3)}
          </div>
          <div className="kpi-sub">vs. training cohort mean</div>
        </div>
      </div>

      {warnings.map((warning) => (
        <div className="alert alert-warn" key={warning} role="status">
          <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>{warning}</span>
        </div>
      ))}

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Progression-free interval probability curve</h2>
            <p className="card-caption">
              Hover to inspect estimated PFI-free probability · {result.case_label ? `Tag ${result.case_label} · ` : ''}
              Age {result.clinical.age_years}, {result.clinical.sex.toLowerCase()}, Stage {result.clinical.stage}
            </p>
          </div>
          <button
            id="download-pdf-btn"
            type="button"
            className="btn btn-secondary"
            onClick={handleDownloadPdf}
            disabled={downloading}
          >
            <FileDown size={15} />
            {downloading ? 'Preparing PDF…' : 'Download PDF'}
          </button>
        </div>

        <SurvivalChart curve={result.curve} horizons={result.horizons} />

        {pdfError && (
          <div className="alert alert-error" style={{ marginTop: '12px' }}>
            <span>{pdfError}</span>
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Model contribution breakdown</h2>
            <p className="card-caption">
              Six largest associations with log relative hazard (not causal effects or treatment recommendations).
            </p>
          </div>
        </div>

        <ContributionChart
          factors={result.explanation.factors}
          totalLogHazard={result.explanation.log_relative_hazard}
        />

        <div className="provenance-bar">
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
            <ShieldCheck size={14} color="#0F766E" />
            Model <span className="mono">v{result.package_version}</span> · SHA-256{' '}
            <span className="mono">{result.model_sha256.slice(0, 12)}…</span>
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
            {result.saved ? (
              <>
                <CheckCircle2 size={14} color="#0F766E" />
                Saved to {result.storage_backend === 'firestore' ? 'Firestore' : 'local demo'}
              </>
            ) : (
              'Not saved (stateless run)'
            )}
          </span>
        </div>
      </section>
    </div>
  )
}
