import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { formatDate, formatRupees } from '../format'

const ORDER_STATUSES = [
  'Placed',
  'Confirmed',
  'Processing',
  'Shipped',
  'Delivered',
  'Cancelled',
  'Returned',
  'RTO',
  'Refunded',
]

const CHANNELS = ['Shopify', 'Instagram', 'Amazon', 'WhatsApp', 'Website']
const PAYMENT_METHODS = ['UPI', 'Card', 'COD', 'NetBanking']

export function OrdersView({
  isOwner,
  refreshTick,
  onDataChanged,
  onUnauthorized,
}) {
  const [orders, setOrders] = useState(null)
  const [customers, setCustomers] = useState([])
  const [products, setProducts] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [busyId, setBusyId] = useState(null)

  const [form, setForm] = useState({
    customer_id: '',
    product_id: '',
    quantity: 1,
    discount_amount: 0,
    source: 'Shopify',
    payment_method: 'UPI',
    payment_status: 'Paid',
    order_status: 'Confirmed',
    shipping_cost: 60,
    gateway_fee: 25,
  })

  useEffect(() => {
    let active = true

    Promise.all([
      apiRequest('/orders', {
        params: { order_status: statusFilter || undefined },
      }),
      apiRequest('/customers'),
      apiRequest('/products'),
    ])
      .then(([ordersRes, customersRes, productsRes]) => {
        if (!active) return
        setError('')
        setOrders(ordersRes.orders || [])
        const custList = customersRes.customers || []
        const prodList = productsRes.products || []
        setCustomers(custList)
        setProducts(prodList)
        setForm((prev) => ({
          ...prev,
          customer_id: prev.customer_id || String(custList[0]?.customer_id || ''),
          product_id: prev.product_id || String(prodList[0]?.product_id || ''),
        }))
      })
      .catch((err) => {
        if (!active) return
        if (err.status === 401) {
          onUnauthorized()
          return
        }
        setError(err.message || 'Failed to load orders.')
      })

    return () => {
      active = false
    }
  }, [statusFilter, refreshTick, onUnauthorized])

  const selectedProduct = products.find(
    (p) => String(p.product_id) === String(form.product_id)
  )
  const computedTotal = Math.max(
    0,
    Number(selectedProduct?.selling_price || 0) * Number(form.quantity || 0) -
      Number(form.discount_amount || 0)
  )

  async function handleCreateOrder(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setBusyId('create')
    try {
      const payload = {
        customer_id: Number(form.customer_id),
        source: form.source,
        payment_method: form.payment_method,
        payment_status: form.payment_status,
        order_status: form.order_status,
        shipping_cost: Number(form.shipping_cost || 0),
        items: [
          {
            product_id: Number(form.product_id),
            quantity: Number(form.quantity),
            discount_amount: Number(form.discount_amount || 0),
          },
        ],
      }

      if (form.payment_status === 'Paid') {
        payload.payment = {
          amount: Number(computedTotal.toFixed(2)),
          payment_method: form.payment_method,
          payment_status: 'Paid',
          gateway: form.payment_method === 'COD' ? 'Shiprocket' : 'Razorpay',
          gateway_fee: Number(form.gateway_fee || 0),
        }
      }

      const res = await apiRequest('/orders', { method: 'POST', body: payload })
      setNotice(`Created Order #${res.order_id} (${formatRupees(res.order_total)}).`)
      setShowForm(false)
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setBusyId(null)
    }
  }

  async function handleStatusChange(orderId, nextStatus) {
    setError('')
    setNotice('')
    setBusyId(orderId)
    try {
      await apiRequest(`/orders/${orderId}/status`, {
        method: 'PATCH',
        body: { order_status: nextStatus },
      })
      setNotice(`Order #${orderId} updated to ${nextStatus}.`)
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setBusyId(null)
    }
  }

  async function handleMarkPaid(order) {
    setError('')
    setNotice('')
    setBusyId(order.order_id)
    const amountDue =
      order.remaining_balance > 0
        ? Number(order.remaining_balance)
        : Number(order.order_total)
    try {
      await apiRequest('/payments', {
        method: 'POST',
        body: {
          order_id: order.order_id,
          amount: amountDue,
          payment_method: order.payment_method,
          payment_status: 'Paid',
          gateway: order.payment_method === 'COD' ? 'Shiprocket' : 'Razorpay',
          gateway_fee: 0,
        },
      })
      setNotice(`Settled ${formatRupees(amountDue)} for Order #${order.order_id}.`)
      onDataChanged()
    } catch (err) {
      if (err.status === 401) return onUnauthorized()
      setError(err.message)
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="view-section">
      <div className="section-heading">
        <div>
          <h2>Orders & Fulfillment</h2>
          <p>Create orders, record COD payments, and update fulfillment / RTO status</p>
        </div>
        <div className="toolbar-actions">
          <select
            className="select-input"
            aria-label="Filter orders by status"
            value={statusFilter}
            onChange={(e) => {
              setOrders(null)
              setStatusFilter(e.target.value)
            }}
          >
            <option value="">All statuses</option>
            {ORDER_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          {isOwner && (
            <button
              type="button"
              className="btn-accent"
              onClick={() => setShowForm((v) => !v)}
            >
              {showForm ? 'Close form' : '+ New order'}
            </button>
          )}
        </div>
      </div>

      {!isOwner && (
        <p className="status-message">
          Signed in as <strong>Analyst</strong> (read-only). Sign in as{' '}
          <strong>Demo Owner</strong> to create orders or change statuses.
        </p>
      )}
      {notice && <p className="status-message status-success">{notice}</p>}
      {error && (
        <p className="status-message status-error" role="alert">
          {error}
        </p>
      )}

      {isOwner && showForm && (
        <form className="panel form-panel" onSubmit={handleCreateOrder}>
          <div className="panel-heading">
            <div>
              <h2>Create order</h2>
              <p>Total auto-calculated from catalogue price: {formatRupees(computedTotal)}</p>
            </div>
          </div>

          <div className="form-grid">
            <label className="auth-field">
              <span>Customer</span>
              <select
                className="select-input"
                value={form.customer_id}
                onChange={(e) => setForm({ ...form, customer_id: e.target.value })}
                required
              >
                {customers.map((c) => (
                  <option key={c.customer_id} value={c.customer_id}>
                    {c.name} ({c.pincode})
                  </option>
                ))}
              </select>
            </label>

            <label className="auth-field">
              <span>Product</span>
              <select
                className="select-input"
                value={form.product_id}
                onChange={(e) => setForm({ ...form, product_id: e.target.value })}
                required
              >
                {products.map((p) => (
                  <option key={p.product_id} value={p.product_id}>
                    {p.name} ({formatRupees(p.selling_price)})
                  </option>
                ))}
              </select>
            </label>

            <label className="auth-field">
              <span>Quantity</span>
              <input
                type="number"
                min={1}
                value={form.quantity}
                onChange={(e) => setForm({ ...form, quantity: e.target.value })}
                required
              />
            </label>

            <label className="auth-field">
              <span>Discount (₹)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                value={form.discount_amount}
                onChange={(e) =>
                  setForm({ ...form, discount_amount: e.target.value })
                }
              />
            </label>

            <label className="auth-field">
              <span>Sales Channel</span>
              <select
                className="select-input"
                value={form.source}
                onChange={(e) => setForm({ ...form, source: e.target.value })}
              >
                {CHANNELS.map((ch) => (
                  <option key={ch} value={ch}>
                    {ch}
                  </option>
                ))}
              </select>
            </label>

            <label className="auth-field">
              <span>Payment Method</span>
              <select
                className="select-input"
                value={form.payment_method}
                onChange={(e) =>
                  setForm({ ...form, payment_method: e.target.value })
                }
              >
                {PAYMENT_METHODS.map((pm) => (
                  <option key={pm} value={pm}>
                    {pm}
                  </option>
                ))}
              </select>
            </label>

            <label className="auth-field">
              <span>Payment Status</span>
              <select
                className="select-input"
                value={form.payment_status}
                onChange={(e) =>
                  setForm({ ...form, payment_status: e.target.value })
                }
              >
                <option value="Paid">Paid</option>
                <option value="Pending">Pending (COD)</option>
              </select>
            </label>

            <label className="auth-field">
              <span>Order Status</span>
              <select
                className="select-input"
                value={form.order_status}
                onChange={(e) =>
                  setForm({ ...form, order_status: e.target.value })
                }
              >
                {ORDER_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </label>

            <label className="auth-field">
              <span>Shipping Cost (₹)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                value={form.shipping_cost}
                onChange={(e) =>
                  setForm({ ...form, shipping_cost: e.target.value })
                }
              />
            </label>

            {form.payment_status === 'Paid' && (
              <label className="auth-field">
                <span>Gateway Fee (₹)</span>
                <input
                  type="number"
                  min={0}
                  step="0.01"
                  value={form.gateway_fee}
                  onChange={(e) =>
                    setForm({ ...form, gateway_fee: e.target.value })
                  }
                />
              </label>
            )}
          </div>

          <div className="form-actions">
            <button
              type="submit"
              className="btn-accent"
              disabled={busyId === 'create'}
            >
              {busyId === 'create'
                ? 'Saving...'
                : `Create order (${formatRupees(computedTotal)})`}
            </button>
          </div>
        </form>
      )}

      <div className="panel table-panel">
        {orders === null ? (
          <p className="chart-empty">Loading orders...</p>
        ) : orders.length === 0 ? (
          <p className="chart-empty">No orders match this filter.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Date</th>
                  <th>Customer</th>
                  <th>Channel</th>
                  <th>Units</th>
                  <th>Total</th>
                  <th>Payment</th>
                  <th>Fulfillment Status</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.order_id}>
                    <td className="mono">#{order.order_id}</td>
                    <td>{formatDate(order.order_date)}</td>
                    <td>{order.customer}</td>
                    <td>
                      <span className="pill">{order.source}</span>
                    </td>
                    <td>{order.units}</td>
                    <td className="num">{formatRupees(order.order_total)}</td>
                    <td>
                      <div className="cell-inline">
                        <span
                          className={`pill ${
                            order.payment_status === 'Paid'
                              ? 'pill-ok'
                              : 'pill-warn'
                          }`}
                        >
                          {order.payment_status}
                        </span>
                        {isOwner &&
                          order.payment_status !== 'Paid' &&
                          !['Cancelled', 'RTO', 'Returned', 'Refunded'].includes(
                            order.order_status
                          ) && (
                            <button
                              type="button"
                              className="btn-mini"
                              disabled={busyId === order.order_id}
                              onClick={() => handleMarkPaid(order)}
                            >
                              Mark Paid
                            </button>
                          )}
                      </div>
                    </td>
                    <td>
                      {isOwner ? (
                        <select
                          className="select-inline"
                          aria-label={`Order ${order.order_id} status`}
                          value={order.order_status}
                          disabled={
                            busyId === order.order_id ||
                            (order.allowed_next_statuses &&
                              order.allowed_next_statuses.length === 0)
                          }
                          onChange={(e) =>
                            handleStatusChange(order.order_id, e.target.value)
                          }
                        >
                          <option value={order.order_status}>
                            {order.order_status}
                          </option>
                          {(order.allowed_next_statuses || []).map((s) => (
                            <option key={s} value={s}>
                              → {s}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <span
                          className={`pill ${
                            ['RTO', 'Returned', 'Cancelled'].includes(
                              order.order_status
                            )
                              ? 'pill-bad'
                              : 'pill-ok'
                          }`}
                        >
                          {order.order_status}
                        </span>
                      )}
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
