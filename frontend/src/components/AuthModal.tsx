import { useState } from 'react'
import { createUserWithEmailAndPassword, signInWithEmailAndPassword } from 'firebase/auth'
import { AlertCircle, Shield, X } from 'lucide-react'
import { auth, isFirebaseConfigured } from '../firebase'

interface AuthModalProps {
  onClose: () => void
}

export function AuthModal({ onClose }: AuthModalProps) {
  const [mode, setMode] = useState<'signin' | 'signup'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!auth) return
    setBusy(true)
    setError(null)
    try {
      if (mode === 'signin') {
        await signInWithEmailAndPassword(auth, email.trim(), password)
      } else {
        await createUserWithEmailAndPassword(auth, email.trim(), password)
      }
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="auth-modal-title">
      <div className="modal">
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Shield size={18} color="#0F766E" />
            <h2 id="auth-modal-title" className="card-title">
              {isFirebaseConfigured ? 'Firebase Account' : 'Local Demo Mode'}
            </h2>
          </div>
          <button type="button" className="btn-ghost" onClick={onClose} aria-label="Close modal">
            <X size={16} />
          </button>
        </div>

        {!isFirebaseConfigured ? (
          <div className="form-stack">
            <div className="alert alert-info">
              <span>
                Firebase keys are not set in <span className="mono">.env</span> yet. The workbench is running in{' '}
                <strong>Local Demo Mode</strong> using a local JSON history store.
              </span>
            </div>
            <p style={{ fontSize: '13px', color: 'var(--ink-secondary)' }}>
              To enable live Firebase Authentication and Firestore persistence, follow{' '}
              <span className="mono">FIREBASE_SETUP.md</span> and populate <span className="mono">VITE_FIREBASE_*</span>{' '}
              and <span className="mono">FIREBASE_SERVICE_ACCOUNT_PATH</span>.
            </p>
            <button type="button" className="btn btn-primary btn-full" onClick={onClose}>
              Continue in Local Demo Mode
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="form-stack">
            <div className="segmented">
              <button
                type="button"
                className={`segmented-btn ${mode === 'signin' ? 'active' : ''}`}
                onClick={() => setMode('signin')}
              >
                Sign in
              </button>
              <button
                type="button"
                className={`segmented-btn ${mode === 'signup' ? 'active' : ''}`}
                onClick={() => setMode('signup')}
              >
                Create account
              </button>
            </div>

            <div className="field-group">
              <label htmlFor="auth-email" className="field-label">
                Email
              </label>
              <input
                id="auth-email"
                type="email"
                className="input"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="researcher@institution.org"
              />
            </div>

            <div className="field-group">
              <label htmlFor="auth-password" className="field-label">
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                className="input"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {error && (
              <div className="alert alert-error">
                <AlertCircle size={15} />
                <span>{error}</span>
              </div>
            )}

            <button type="submit" className="btn btn-primary btn-full" disabled={busy}>
              {busy ? 'Authenticating…' : mode === 'signin' ? 'Sign in' : 'Create account'}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
