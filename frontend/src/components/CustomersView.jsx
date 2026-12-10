import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { formatRupees } from '../format'

export function CustomersView({
  isOwner,
  refreshTick,
  onDataChanged,
  onUnauthorized,
}) {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({
    name: '',
    phone: '',
    address: '',
    pincode: '',
  })

  useEffect(() => {
    let active = true

    Promise.all([
      apiRequest('/customers'),
      apiRequest('/analytics/customers'),
    ])
      .then(([listRes, statsRes]) => {
        if (!active) return
        setError('')
        const statsById = new Map(
          (statsRes.customers || []).map((c) => [c.customer_id, c])
        )
        const merged = (listRes.customers || []).map((c) => {
          const stat = statsById.get(c.customer_id)
          return {
            ...c,
            total_orders: stat?.total_orders ?? 0,
            revenue: stat?.revenue ?? 0,
            average_order_value: stat?.average_order_value ?? 0,
          }
        })
        merged.sort((a, b) => b.revenue - a.revenue)
        setRows(merged)
      })
      .catch((err) => {
        if (!active) return
        if (err.status === 401) return onUnauthorized()
        setError(err.message || 'Failed to load customers.')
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
      await apiRequest('/customers', { method: 'POST', body: form })
      setForm({ name: '', phone: '', address: '', pincode: '' })
      setShowForm(false)
      setNotice('Customer created.')
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="view-section">
      <div className="section-heading">
        <div>
          <h2>Customers & Lifetime Value</h2>
          <p>Order frequency, lifetime revenue, and repeat-buyer status</p>
        </div>
        {isOwner && (
          <button
            type="button"
            className="btn-accent"
            onClick={() => setShowForm((v) => !v)}
          >
            {showForm ? 'Close form' : '+ Add customer'}
          </button>
        )}
      </div>

      {!isOwner && (
        <p className="status-message">
          Signed in as <strong>Analyst</strong> (read-only). Sign in as{' '}
          <strong>Demo Owner</strong> to add customers.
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
              <span>Full Name</span>
              <input
                type="text"
                placeholder="Priya Menon"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
              />
            </label>
            <label className="auth-field">
              <span>Phone</span>
              <input
                type="text"
                placeholder="+919820001122"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                required
              />
            </label>
            <label className="auth-field">
              <span>Address</span>
              <input
                type="text"
                placeholder="Koramangala, Bengaluru"
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
                required
              />
            </label>
            <label className="auth-field">
              <span>Pincode</span>
              <input
                type="text"
                placeholder="560034"
                value={form.pincode}
                onChange={(e) => setForm({ ...form, pincode: e.target.value })}
                required
              />
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="btn-accent" disabled={saving}>
              {saving ? 'Saving...' : 'Save customer'}
            </button>
          </div>
        </form>
      )}

      <div className="panel table-panel">
        {rows === null ? (
          <p className="chart-empty">Loading customers...</p>
        ) : rows.length === 0 ? (
          <p className="chart-empty">No customers found.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>Phone</th>
                  <th>Location</th>
                  <th>Paid Orders</th>
                  <th>Lifetime Revenue</th>
                  <th>Avg Order Value</th>
                  <th>Segment</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.customer_id}>
                    <td>
                      <strong>{c.name}</strong>
                    </td>
                    <td className="mono">{c.phone}</td>
                    <td>
                      {c.address} ({c.pincode})
                    </td>
                    <td>{c.total_orders}</td>
                    <td className="num">{formatRupees(c.revenue)}</td>
                    <td className="num">{formatRupees(c.average_order_value)}</td>
                    <td>
                      <span
                        className={`pill ${
                          c.total_orders > 1
                            ? 'pill-ok'
                            : c.total_orders === 1
                              ? 'pill-info'
                              : ''
                        }`}
                      >
                        {c.total_orders > 1
                          ? 'Repeat'
                          : c.total_orders === 1
                            ? 'First-time'
                            : 'Prospect'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  )
}
