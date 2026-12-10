import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { formatPercent, formatRupees } from '../format'

export function ProductsView({
  isOwner,
  refreshTick,
  onDataChanged,
  onUnauthorized,
}) {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [editDraft, setEditDraft] = useState({ selling_price: '', cost_price: '' })
  const [newProduct, setNewProduct] = useState({
    name: '',
    selling_price: '',
    cost_price: '',
  })
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let active = true

    Promise.all([
      apiRequest('/products'),
      apiRequest('/analytics/products'),
    ])
      .then(([catalogRes, statsRes]) => {
        if (!active) return
        setError('')
        const statsById = new Map(
          (statsRes.products || []).map((s) => [s.product_id, s])
        )
        const merged = (catalogRes.products || []).map((p) => {
          const stat = statsById.get(p.product_id)
          const margin =
            p.selling_price > 0
              ? ((p.selling_price - p.cost_price) / p.selling_price) * 100
              : 0
          return {
            ...p,
            units_sold: stat?.units_sold ?? 0,
            revenue: stat?.revenue ?? 0,
            margin_percentage: stat?.product_margin_percentage ?? margin,
          }
        })
        setRows(merged)
      })
      .catch((err) => {
        if (!active) return
        if (err.status === 401) return onUnauthorized()
        setError(err.message || 'Failed to load products.')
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
      await apiRequest('/products', {
        method: 'POST',
        body: {
          name: newProduct.name,
          selling_price: Number(newProduct.selling_price),
          cost_price: Number(newProduct.cost_price),
        },
      })
      setNewProduct({ name: '', selling_price: '', cost_price: '' })
      setShowForm(false)
      setNotice('Product added to catalog.')
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function handleSaveEdit(productId) {
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(`/products/${productId}`, {
        method: 'PATCH',
        body: {
          selling_price: Number(editDraft.selling_price),
          cost_price: Number(editDraft.cost_price),
        },
      })
      setEditingId(null)
      setNotice('Product pricing updated.')
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(productId) {
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(`/products/${productId}`, { method: 'DELETE' })
      setNotice('Product deleted.')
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
          <h2>Products & Margins</h2>
          <p>Catalogue pricing, COGS, units sold, and gross margin across all SKUs</p>
        </div>
        {isOwner && (
          <button
            type="button"
            className="btn-accent"
            onClick={() => setShowForm((v) => !v)}
          >
            {showForm ? 'Close form' : '+ Add product'}
          </button>
        )}
      </div>

      {!isOwner && (
        <p className="status-message">
          Signed in as <strong>Analyst</strong> (read-only). Sign in as{' '}
          <strong>Demo Owner</strong> to add or edit products.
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
              <span>Product Name</span>
              <input
                type="text"
                placeholder="Saffron Brightening Mask (100g)"
                value={newProduct.name}
                onChange={(e) =>
                  setNewProduct({ ...newProduct, name: e.target.value })
                }
                required
              />
            </label>
            <label className="auth-field">
              <span>Selling Price (₹)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                value={newProduct.selling_price}
                onChange={(e) =>
                  setNewProduct({ ...newProduct, selling_price: e.target.value })
                }
                required
              />
            </label>
            <label className="auth-field">
              <span>Cost Price / COGS (₹)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                value={newProduct.cost_price}
                onChange={(e) =>
                  setNewProduct({ ...newProduct, cost_price: e.target.value })
                }
                required
              />
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="btn-accent" disabled={saving}>
              {saving ? 'Saving...' : 'Save product'}
            </button>
          </div>
        </form>
      )}

      <div className="panel table-panel">
        {rows === null ? (
          <p className="chart-empty">Loading products...</p>
        ) : rows.length === 0 ? (
          <p className="chart-empty">No products added yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Selling Price</th>
                  <th>Cost Price</th>
                  <th>Margin</th>
                  <th>Units Sold</th>
                  <th>Paid Revenue</th>
                  {isOwner && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map((p) => {
                  const isEditing = editingId === p.product_id
                  return (
                    <tr key={p.product_id}>
                      <td>
                        <strong>{p.name}</strong>
                      </td>
                      <td className="num">
                        {isEditing ? (
                          <input
                            className="inline-num"
                            type="number"
                            min={0}
                            step="0.01"
                            value={editDraft.selling_price}
                            onChange={(e) =>
                              setEditDraft({
                                ...editDraft,
                                selling_price: e.target.value,
                              })
                            }
                          />
                        ) : (
                          formatRupees(p.selling_price)
                        )}
                      </td>
                      <td className="num">
                        {isEditing ? (
                          <input
                            className="inline-num"
                            type="number"
                            min={0}
                            step="0.01"
                            value={editDraft.cost_price}
                            onChange={(e) =>
                              setEditDraft({
                                ...editDraft,
                                cost_price: e.target.value,
                              })
                            }
                          />
                        ) : (
                          formatRupees(p.cost_price)
                        )}
                      </td>
                      <td>
                        <span className="pill pill-ok">
                          {formatPercent(p.margin_percentage, 1)}
                        </span>
                      </td>
                      <td>{p.units_sold}</td>
                      <td className="num">{formatRupees(p.revenue)}</td>
                      {isOwner && (
                        <td>
                          <div className="cell-inline">
                            {isEditing ? (
                              <>
                                <button
                                  type="button"
                                  className="btn-mini"
                                  disabled={saving}
                                  onClick={() => handleSaveEdit(p.product_id)}
                                >
                                  Save
                                </button>
                                <button
                                  type="button"
                                  className="btn-mini btn-mini-muted"
                                  onClick={() => setEditingId(null)}
                                >
                                  Cancel
                                </button>
                              </>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  className="btn-mini"
                                  onClick={() => {
                                    setEditingId(p.product_id)
                                    setEditDraft({
                                      selling_price: String(p.selling_price),
                                      cost_price: String(p.cost_price),
                                    })
                                  }}
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  className="btn-mini btn-mini-danger"
                                  disabled={saving}
                                  onClick={() => handleDelete(p.product_id)}
                                >
                                  Delete
                                </button>
                              </>
                            )}
                          </div>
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
