import { AlertTriangle, ShieldCheck } from 'lucide-react'
import type { ModelMetadataResponse } from '../types'

interface ModelInfoViewProps {
  metadata: ModelMetadataResponse | null
}

export function ModelInfoView({ metadata }: ModelInfoViewProps) {
  if (!metadata) {
    return (
      <div className="card empty-panel" style={{ minHeight: '260px' }}>
        <p className="empty-desc">Loading model manifest and validation summary…</p>
      </div>
    )
  }

  const metrics = metadata.exploratory_metrics
  const diff = metrics.paired_diff_combined_minus_clinical

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Model &amp; Validation Transparency</h1>
          <p className="page-subtitle">
            Artifact integrity, exploratory Phase 3 performance benchmarks, required gene panel, and regulatory scope.
          </p>
        </div>
      </div>

      <div className="alert alert-warn" style={{ marginBottom: '20px' }}>
        <AlertTriangle size={17} style={{ flexShrink: 0, marginTop: '2px' }} />
        <span>
          <strong>Not cleared for clinical use:</strong> {metrics.note} Independent multi-center validation and applicable
          medical device regulatory review (e.g., CDSCO / FDA / CE-MDR) are required before any patient-care deployment.
        </span>
      </div>

      <div className="info-grid" style={{ marginBottom: '20px' }}>
        <section className="card">
          <div className="card-header">
            <h2 className="card-title">Deployed Artifact Provenance</h2>
            <ShieldCheck size={18} color="#0F766E" />
          </div>
          <dl className="kv-list" style={{ margin: 0 }}>
            <dt className="kv-key">Model type</dt>
            <dd className="kv-val">{metadata.model}</dd>
            <dt className="kv-key">Package version</dt>
            <dd className="kv-val mono">v{metadata.package_version}</dd>
            <dt className="kv-key">Artifact SHA-256</dt>
            <dd className="kv-val mono" style={{ fontSize: '11.5px' }}>
              {metadata.model_sha256}
            </dd>
            <dt className="kv-key">Endpoint</dt>
            <dd className="kv-val">{metadata.endpoint}</dd>
            <dt className="kv-key">Training set</dt>
            <dd className="kv-val tnum">
              {metadata.training_patients} patients ({metadata.training_events} PFI events)
            </dd>
            <dt className="kv-key">Expression scale</dt>
            <dd className="kv-val mono" style={{ fontSize: '11.5px' }}>
              {metadata.expression_scale}
            </dd>
          </dl>
        </section>

        <section className="card">
          <div className="card-header">
            <h2 className="card-title">Known Limitations &amp; Governance</h2>
          </div>
          <ul className="limitations-list">
            {metadata.limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card" style={{ marginBottom: '20px' }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">Exploratory Internal Evaluation (Phase 3)</h2>
            <p className="card-caption">
              {metrics.cohort} · {metrics.split}
            </p>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>C-index (95% bootstrap CI)</th>
                <th>CI range</th>
                <th>3-yr IPCW Brier</th>
                <th>5-yr IPCW Brier</th>
              </tr>
            </thead>
            <tbody>
              {metrics.models.map((row) => (
                <tr key={row.name}>
                  <td style={{ fontWeight: row.name.includes('Combined') ? 600 : 400 }}>{row.name}</td>
                  <td className="mono tnum">
                    {row.c_index.toFixed(3)} ({row.ci_low.toFixed(3)}–{row.ci_high.toFixed(3)})
                  </td>
                  <td style={{ minWidth: '170px' }}>
                    <div
                      style={{
                        position: 'relative',
                        height: '12px',
                        background: '#EEF3F1',
                        borderRadius: '999px',
                      }}
                    >
                      <div
                        style={{
                          position: 'absolute',
                          left: `${((row.ci_low - 0.4) / 0.5) * 100}%`,
                          width: `${((row.ci_high - row.ci_low) / 0.5) * 100}%`,
                          top: '2px',
                          bottom: '2px',
                          borderRadius: '999px',
                          background: row.name.includes('Combined') ? '#0F766E' : '#7C948E',
                          opacity: 0.75,
                        }}
                      />
                      <div
                        style={{
                          position: 'absolute',
                          left: `${((row.c_index - 0.4) / 0.5) * 100}%`,
                          top: '0px',
                          bottom: '0px',
                          width: '3px',
                          marginLeft: '-1.5px',
                          borderRadius: '2px',
                          background: '#142B27',
                        }}
                      />
                    </div>
                  </td>
                  <td className="mono tnum">{row.brier_3y.toFixed(3)}</td>
                  <td className="mono tnum">{row.brier_5y.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="field-hint" style={{ marginTop: '12px' }}>
          Paired difference (Combined minus Clinical): <span className="mono tnum">+{diff.delta_c_index.toFixed(3)}</span>{' '}
          (95% CI <span className="mono tnum">{diff.ci_low.toFixed(3)}</span> to{' '}
          <span className="mono tnum">+{diff.ci_high.toFixed(3)}</span>). Because the interval crosses zero, this sample does
          not statistically establish superiority over clinical variables alone.
        </p>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Required Gene Panel ({metadata.required_genes.length} symbols)</h2>
            <p className="card-caption">Top 100 highest-variance genes selected on the TCGA-BRCA training partition.</p>
          </div>
        </div>
        <div className="gene-grid">
          {metadata.required_genes.map((gene) => (
            <span key={gene} className="gene-chip">
              {gene}
            </span>
          ))}
        </div>
      </section>
    </div>
  )
}
