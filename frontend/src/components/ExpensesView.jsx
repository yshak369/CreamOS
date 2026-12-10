import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { formatDate, formatRupees } from '../format'

const AD_CATEGORIES = new Set(['meta ads', 'google ads', 'advertising'])
const EXPENSE_PRESETS = [
  'Meta Ads',
  'Google Ads',
  'Packaging',
  'Influencer Marketing',
  'Software',
  'Return Courier',
]

export function ExpensesView({
  isOwner,
  refreshTick,
  onDataChanged,
  onUnauthorized,
}) {
  const [expenses, setExpenses] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({
    category: 'Meta Ads',
    amount: '',
    description: '',
    expense_date: new Date().toISOString().slice(0, 10),
  })

  useEffect(() => {
    let active = true

    apiRequest('/expenses')
      .then((res) => {
        if (!active) return
        setError('')
        setExpenses(res.expenses || [])
      })
      .catch((err) => {
        if (!active) return
        if (err.status === 401) return onUnauthorized()
        setError(err.message || 'Failed to load expenses.')
      })

    return () => {
      active = false
    }
  }, [refreshTick, onUnauthorized])

  async function handleCreate(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest('/expenses', {
        method: 'POST',
        body: {
          category: form.category,
          amount: Number(form.amount),
          description: form.description || null,
          expense_date: form.expense_date
            ? `${form.expense_date}T10:00:00`
            : null,
        },
      })
      setForm({
        category: 'Meta Ads',
        amount: '',
        description: '',
        expense_date: new Date().toISOString().slice(0, 10),
      })
      setShowForm(false)
      setNotice('Expense recorded. Net profit updated.')
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(expenseId) {
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(`/expenses/${expenseId}`, { method: 'DELETE' })
      setNotice('Expense removed.')
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const totalAds = (expenses || [])
    .filter((e) => AD_CATEGORIES.has(String(e.category).toLowerCase()))
    .reduce((sum, e) => sum + Number(e.amount || 0), 0)

  const totalOther = (expenses || [])
    .filter((e) => !AD_CATEGORIES.has(String(e.category).toLowerCase()))
    .reduce((sum, e) => sum + Number(e.amount || 0), 0)

  return (
    <section className="view-section">
      <div className="section-heading">
        <div>
          <h2>Marketing & Operating Expenses</h2>
          <p>Log ad spend and overheads to keep net profit accurate</p>
        </div>
        {isOwner && (
          <button
            type="button"
            className="btn-accent"
            onClick={() => setShowForm((v) => !v)}
          >
            {showForm ? 'Close form' : '+ Log expense'}
          </button>
        )}
      </div>

      <section className="metrics-grid metrics-grid-2">
        <article className="metric-card">
          <p>Advertising Spend</p>
          <h3>{formatRupees(totalAds)}</h3>
          <span>Meta Ads, Google Ads, Advertising</span>
        </article>
        <article className="metric-card">
          <p>Other Operating Expenses</p>
          <h3>{formatRupees(totalOther)}</h3>
          <span>Packaging, tools, courier & overhead</span>
        </article>
      </section>

      {!isOwner && (
        <p className="status-message">
          Signed in as <strong>Analyst</strong> (read-only). Sign in as{' '}
          <strong>Demo Owner</strong> to log or delete expenses.
        </p>
      )}
      {notice && <p className="status-message status-success">{notice}</p>}
      {error && (
        <p className="status-message status-error" role="alert">
          {error}
        </p>
      )}

      {isOwner && showForm && (
        <form className="panel form-panel" onSubmit={handleCreate}>
          <div className="form-grid">
            <label className="auth-field">
              <span>Category</span>
              <select
                className="select-input"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
              >
                {EXPENSE_PRESETS.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </label>

            <label className="auth-field">
              <span>Amount (₹)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                placeholder="1500"
                value={form.amount}
                onChange={(e) => setForm({ ...form, amount: e.target.value })}
                required
              />
            </label>

            <label className="auth-field">
              <span>Expense Date</span>
              <input
                type="date"
                value={form.expense_date}
                onChange={(e) =>
                  setForm({ ...form, expense_date: e.target.value })
                }
              />
            </label>

            <label className="auth-field">
              <span>Description</span>
              <input
                type="text"
                placeholder="December retargeting ad set"
                value={form.description}
                onChange={(e) =>
                  setForm({ ...form, description: e.target.value })
                }
              />
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="btn-accent" disabled={saving}>
              {saving ? 'Saving...' : 'Save expense'}
            </button>
          </div>
        </form>
      )}

      <div className="panel table-panel">
        {expenses === null ? (
          <p className="chart-empty">Loading expenses...</p>
        ) : expenses.length === 0 ? (
          <p className="chart-empty">No expenses recorded yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Category</th>
                  <th>Description</th>
                  <th>Amount</th>
                  {isOwner && <th>Action</th>}
                </tr>
              </thead>
              <tbody>
                {expenses.map((exp) => {
                  const isAd = AD_CATEGORIES.has(
                    String(exp.category).toLowerCase()
                  )
                  return (
                    <tr key={exp.expense_id}>
                      <td>{formatDate(exp.expense_date)}</td>
                      <td>
                        <span className={`pill ${isAd ? 'pill-info' : ''}`}>
                          {exp.category}
                        </span>
                      </td>
                      <td>{exp.description || '—'}</td>
                      <td className="num">{formatRupees(exp.amount)}</td>
                      {isOwner && (
                        <td>
                          <button
                            type="button"
                            className="btn-mini btn-mini-danger"
                            disabled={saving}
                            onClick={() => handleDelete(exp.expense_id)}
                          >
                            Delete
                          </button>
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  )
}
