import { useCallback, useEffect, useState } from 'react'
import { onAuthStateChanged, signOut, type User } from 'firebase/auth'
import { Activity, AlertTriangle, ClipboardList, LogOut, ShieldCheck, User as UserIcon } from 'lucide-react'
import {
  deleteAssessment,
  fetchAssessments,
  fetchHealth,
  fetchModelMetadata,
  predictCsv,
  predictSynthetic,
} from './api'
import { AssessmentResult } from './components/AssessmentResult'
import { AuthModal } from './components/AuthModal'
import { ClinicalForm } from './components/ClinicalForm'
import { HistoryView } from './components/HistoryView'
import { ModelInfoView } from './components/ModelInfoView'
import { auth, isFirebaseConfigured } from './firebase'
import type { AssessmentRecord, ClinicalInput, HealthResponse, ModelMetadataResponse, PredictionResponse } from './types'

type Tab = 'assess' | 'history' | 'model'

export default function App() {
  const [tab, setTab] = useState<Tab>('assess')
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [metadata, setMetadata] = useState<ModelMetadataResponse | null>(null)
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  const [history, setHistory] = useState<AssessmentRecord[]>([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState<string | null>(null)

  const [user, setUser] = useState<User | null>(null)
  const [authModalOpen, setAuthModalOpen] = useState(false)

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {})
    fetchModelMetadata().then(setMetadata).catch(() => {})
  }, [])

  useEffect(() => {
    if (!auth) return
    return onAuthStateChanged(auth, setUser)
  }, [])

  const loadHistory = useCallback(async () => {
    if (isFirebaseConfigured && !user) {
      setHistory([])
      return
    }
    setHistoryLoading(true)
    setHistoryError(null)
    try {
      const rows = await fetchAssessments()
      setHistory(rows)
    } catch (err) {
      setHistoryError(err instanceof Error ? err.message : 'Unable to load assessment history.')
    } finally {
      setHistoryLoading(false)
    }
  }, [user])

  useEffect(() => {
    if (tab === 'history') {
      loadHistory()
    }
  }, [tab, loadHistory])

  const handleSynthetic = async (clinical: ClinicalInput, caseLabel: string, saveToHistory: boolean) => {
    setSubmitting(true)
    setSubmitError(null)
    try {
      const res = await predictSynthetic({ clinical, caseLabel, saveToHistory })
      setPrediction(res)
      if (res.saved) loadHistory()
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Prediction failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleCsv = async (
    clinical: ClinicalInput,
    file: File,
    confirmScale: boolean,
    caseLabel: string,
    saveToHistory: boolean,
  ) => {
    setSubmitting(true)
    setSubmitError(null)
    try {
      const res = await predictCsv({ clinical, file, confirmScale, caseLabel, saveToHistory })
      setPrediction(res)
      if (res.saved) loadHistory()
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'CSV assessment failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (id: string) => {
    try {
      await deleteAssessment(id)
      setHistory((prev) => prev.filter((item) => item.assessment_id !== id))
    } catch (err) {
      setHistoryError(err instanceof Error ? err.message : 'Delete failed.')
    }
  }

  const firebaseLive = health?.auth_mode === 'firebase'

  return (
    <>
      <div className="safety-banner" role="banner">
        <AlertTriangle size={14} style={{ flexShrink: 0 }} />
        <span>
          <strong>Pre-clinical research prototype:</strong> Not validated or cleared for clinical diagnosis or treatment
          decisions. Use synthetic or de-identified data only.
        </span>
      </div>

      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">
              <Activity size={19} />
            </div>
            <div className="brand-text">
              <span className="brand-title">OncoPrognosis Workbench</span>
              <span className="brand-sub">Multimodal PFI · v{health?.model_version ?? '0.4.0'}</span>
            </div>
          </div>

          <nav className="nav-tabs" aria-label="Primary navigation">
            <button
              id="nav-assess"
              type="button"
              className={`nav-tab ${tab === 'assess' ? 'active' : ''}`}
              onClick={() => setTab('assess')}
            >
              <Activity size={14} />
              Assessment
            </button>
            <button
              id="nav-history"
              type="button"
              className={`nav-tab ${tab === 'history' ? 'active' : ''}`}
              onClick={() => setTab('history')}
            >
              <ClipboardList size={14} />
              Case History
            </button>
            <button
              id="nav-model"
              type="button"
              className={`nav-tab ${tab === 'model' ? 'active' : ''}`}
              onClick={() => setTab('model')}
            >
              <ShieldCheck size={14} />
              Model &amp; Validation
            </button>
          </nav>

          <div className="header-actions">
            <span className={`env-chip ${firebaseLive ? 'live' : ''}`} title="Backend authentication and storage mode">
              <span className="env-dot" />
              {firebaseLive ? 'Firebase' : 'Local Demo'}
            </span>

            {user && auth ? (
              <button
                id="signout-btn"
                type="button"
                className="btn btn-ghost"
                onClick={() => signOut(auth!)}
                title={user.email ?? 'Signed in'}
              >
                <LogOut size={14} />
                Sign out
              </button>
            ) : (
              <button id="auth-open-btn" type="button" className="btn btn-ghost" onClick={() => setAuthModalOpen(true)}>
                <UserIcon size={14} />
                {isFirebaseConfigured ? 'Sign in' : 'Mode'}
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="container">
        {tab === 'assess' && (
          <>
            <div className="page-header">
              <div>
                <h1 className="page-title">Breast Cancer PFI Assessment</h1>
                <p className="page-subtitle">
                  Combine clinical covariates with compatible TCGA-BRCA HiSeqV2 gene expression to explore estimated
                  3-year and 5-year progression-free interval (PFI) outcomes.
                </p>
              </div>
            </div>

            <div className="workbench-grid">
              <ClinicalForm
                metadata={metadata}
                loading={submitting}
                error={submitError}
                storageMode={health?.storage_mode ?? null}
                onSubmitSynthetic={handleSynthetic}
                onSubmitCsv={handleCsv}
              />
              <AssessmentResult result={prediction} />
            </div>
          </>
        )}

        {tab === 'history' && (
          <HistoryView
            records={history}
            loading={historyLoading}
            error={historyError}
            storageMode={health?.storage_mode ?? null}
            onRefresh={loadHistory}
            onDelete={handleDelete}
          />
        )}

        {tab === 'model' && <ModelInfoView metadata={metadata} />}
      </main>

      {authModalOpen && <AuthModal onClose={() => setAuthModalOpen(false)} />}
    </>
  )
}
