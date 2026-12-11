import { useState } from 'react'
import { loginUser, registerUser, startDemoSandbox } from '../api'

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

  async function handleSandboxLaunch() {
    setError('')
    setSubmitting(true)
    try {
      const auth = await startDemoSandbox()
      onAuthSuccess(auth)
    } catch (err) {
      setError(err.message || 'Could not launch demo sandbox')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleShowcaseLogin() {
    setError('')
    setSubmitting(true)
    try {
      const auth = await loginUser(DEMO_EMAIL, DEMO_PASS)
      onAuthSuccess(auth)
    } catch (err) {
      setError(err.message || 'Showcase login failed')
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
          {mode === 'login' ? 'WORKSPACE SIGN IN' : 'CREATE ISOLATED WORKSPACE'}
        </p>
        <h1 className="auth-title">
          {mode === 'login'
            ? 'Sign in to your analytics workspace.'
            : 'Create your CreamOS workspace.'}
        </h1>
        <p className="subtitle">
          {mode === 'login'
            ? 'Workspace-scoped revenue, profit, channel, and retention analytics.'
            : 'Registers an owner account in a dedicated, isolated workspace.'}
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
                : 'Create workspace'}
          </button>
        </form>

        <div className="auth-divider">
          <span>EXPLORE INSTANTLY</span>
        </div>

        <div className="auth-demo-stack">
          <button
            className="btn-demo"
            type="button"
            onClick={handleSandboxLaunch}
            disabled={submitting}
          >
            {submitting
              ? 'Preparing isolated sandbox...'
              : 'Launch Interactive Demo Sandbox (Full Owner CRUD)'}
          </button>

          <button
            className="btn-demo btn-demo-secondary"
            type="button"
            onClick={handleShowcaseLogin}
            disabled={submitting}
          >
            View Clean Showcase (Read-Only Analyst)
          </button>
        </div>

        <p className="auth-hint">
          Sandboxes clone the showcase into an isolated workspace so demo edits never alter interviewer metrics. Read-only login: <code>{DEMO_EMAIL}</code> / <code>{DEMO_PASS}</code>
        </p>

        <div className="auth-switch">
          {mode === 'login' ? (
            <>
              Need your own workspace?{' '}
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
