import { useState } from 'react'
import { loginUser, registerUser } from '../api'

const DEMO_EMAIL = 'demo@creamos.io'
const DEMO_PASS = 'Demo@1234'

export function LoginView({ onAuthSuccess }) {
  const [mode, setMode] = useState('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      const auth =
        mode === 'login'
          ? await loginUser(email, password)
          : await registerUser(name, email, password)
      onAuthSuccess(auth)
    } catch (err) {
      setError(err.message || 'Authentication failed')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleDemoLogin() {
    setError('')
    setSubmitting(true)
    try {
      const auth = await loginUser(DEMO_EMAIL, DEMO_PASS)
      onAuthSuccess(auth)
    } catch (err) {
      setError(err.message || 'Demo login failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-brand">
          <div className="brand-mark">C</div>
          <div>
            <h2>CreamOS</h2>
            <p>E-commerce Business Intelligence</p>
          </div>
        </div>

        <p className="eyebrow">
          {mode === 'login' ? 'WORKSPACE SIGN IN' : 'CREATE ANALYST ACCOUNT'}
        </p>
        <h1 className="auth-title">
          {mode === 'login'
            ? 'Sign in to your analytics workspace.'
            : 'Create your CreamOS account.'}
        </h1>
        <p className="subtitle">
          JWT-protected revenue, profit, channel, and retention analytics.
        </p>

        {error && (
          <p className="auth-error" role="alert">
            {error}
          </p>
        )}

        <form className="auth-form" onSubmit={handleSubmit}>
          {mode === 'register' && (
            <label className="auth-field">
              <span>Full Name</span>
              <input
                type="text"
                placeholder="Aisha Khan"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </label>
          )}

          <label className="auth-field">
            <span>Email</span>
            <input
              type="email"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </label>

          <label className="auth-field">
            <span>Password</span>
            <input
              type="password"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={6}
              required
            />
          </label>

          <button className="btn-primary" type="submit" disabled={submitting}>
            {submitting
              ? 'Signing in (waking free API if idle)...'
              : mode === 'login'
                ? 'Sign in'
                : 'Create account'}
          </button>
        </form>

        <div className="auth-divider">
          <span>OR TRY INSTANTLY</span>
        </div>

        <button
          className="btn-demo"
          type="button"
          onClick={handleDemoLogin}
          disabled={submitting}
        >
          {submitting
            ? 'Waking API & signing in...'
            : `Sign in as Demo Owner (${DEMO_EMAIL})`}
        </button>

        <p className="auth-hint">
          Demo credentials: <code>{DEMO_EMAIL}</code> / <code>{DEMO_PASS}</code>
        </p>

        <div className="auth-switch">
          {mode === 'login' ? (
            <>
              Need an account?{' '}
              <button
                type="button"
                className="link-button"
                onClick={() => {
                  setMode('register')
                  setError('')
                }}
              >
                Register
              </button>
            </>
          ) : (
            <>
              Already have an account?{' '}
              <button
                type="button"
                className="link-button"
                onClick={() => {
                  setMode('login')
                  setError('')
                }}
              >
                Sign in
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
