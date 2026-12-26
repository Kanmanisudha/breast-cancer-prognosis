import { History, RefreshCw, Trash2 } from 'lucide-react'
import type { AssessmentRecord } from '../types'

interface HistoryViewProps {
  records: AssessmentRecord[]
  loading: boolean
  error: string | null
  storageMode: 'firestore' | 'local_json' | null
  onRefresh: () => void
  onDelete: (id: string) => void
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function HistoryView({ records, loading, error, storageMode, onRefresh, onDelete }: HistoryViewProps) {
  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Assessment History</h1>
          <p className="page-subtitle">
            Non-PHI assessment summaries stored in{' '}
            {storageMode === 'firestore' ? 'Firebase Firestore' : 'local demo storage'}. Raw uploaded gene expression CSVs
            are discarded immediately after inference and never persisted.
          </p>
        </div>
        <button id="refresh-history-btn" type="button" className="btn btn-secondary" onClick={onRefresh} disabled={loading}>
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: '16px' }}>
          <span>{error}</span>
        </div>
      )}

      <section className="card" style={{ padding: 0, overflow: 'hidden' }}>
        {records.length === 0 ? (
          <div className="empty-panel" style={{ minHeight: '300px' }}>
            <div className="empty-icon">
              <History size={24} />
            </div>
            <h2 className="empty-title">No saved assessments yet</h2>
            <p className="empty-desc">
              Run an assessment with &ldquo;Save summary to history&rdquo; enabled to see it logged here with model version
              and timestamp provenance.
            </p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Tag</th>
                  <th>Clinical profile</th>
                  <th>Source</th>
                  <th>3-yr risk</th>
                  <th>5-yr risk</th>
                  <th>Log hazard</th>
                  <th>Model</th>
                  <th aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {records.map((rec) => {
                  const h3 = rec.horizons.find((h) => h.years === 3)
                  const h5 = rec.horizons.find((h) => h.years === 5)
                  return (
                    <tr key={rec.assessment_id}>
                      <td className="tnum" style={{ whiteSpace: 'nowrap', color: 'var(--ink-secondary)' }}>
                        {formatDate(rec.created_at)}
                      </td>
                      <td className="mono">{rec.case_label || '—'}</td>
                      <td>
                        Age {rec.clinical.age_years}, {rec.clinical.sex.toLowerCase()}, Stage {rec.clinical.stage}
                      </td>
                      <td>
                        <span className={`badge ${rec.source === 'csv_upload' ? 'badge-teal' : ''}`}>
                          {rec.source === 'csv_upload' ? 'CSV upload' : 'Synthetic'}
                        </span>
                      </td>
                      <td className="tnum" style={{ fontWeight: 600 }}>
                        {h3 ? `${(h3.pfi_event_risk * 100).toFixed(1)}%` : '—'}
                      </td>
                      <td className="tnum" style={{ fontWeight: 600 }}>
                        {h5 ? `${(h5.pfi_event_risk * 100).toFixed(1)}%` : '—'}
                      </td>
                      <td className="mono tnum">
                        {rec.log_relative_hazard >= 0 ? '+' : ''}
                        {rec.log_relative_hazard.toFixed(3)}
                      </td>
                      <td className="mono" style={{ color: 'var(--ink-muted)' }}>
                        v{rec.package_version}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        <button
                          type="button"
                          className="btn-danger-ghost"
                          title="Delete assessment"
                          aria-label={`Delete assessment ${rec.case_label || rec.assessment_id}`}
                          onClick={() => onDelete(rec.assessment_id)}
                        >
                          <Trash2 size={15} />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
