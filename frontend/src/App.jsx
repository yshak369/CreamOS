import './App.css'
import { useEffect, useState } from 'react'
import { clearAuth, fetchAnalytics, getStoredAuth } from './api'
import { AnalyticsCharts } from './components/AnalyticsCharts'
import { LoginView } from './components/LoginView'

function App() {
  const [auth, setAuth] = useState(() => getStoredAuth())
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState('')

  const [orderMetrics, setOrderMetrics] = useState(null)
  const [productMetrics, setProductMetrics] = useState(null)
  const [customerMetrics, setCustomerMetrics] = useState(null)
  const [monthlyMetrics, setMonthlyMetrics] = useState([])
  const [channelMetrics, setChannelMetrics] = useState([])

  useEffect(() => {
    if (!auth?.token) return

    let active = true

    Promise.all([
      fetchAnalytics('/analytics/summary'),
      fetchAnalytics('/analytics/orders'),
      fetchAnalytics('/analytics/products'),
      fetchAnalytics('/analytics/customer-retention'),
      fetchAnalytics('/analytics/monthly'),
      fetchAnalytics('/analytics/channel-profit'),
    ])
      .then(
        ([
          summaryData,
          orderData,
          productData,
          customerData,
          monthlyData,
          channelData,
        ]) => {
          if (!active) return
          setError('')
          setSummary(summaryData)
          setOrderMetrics(orderData)
          setProductMetrics(productData)
          setCustomerMetrics(customerData)
          setMonthlyMetrics(monthlyData.monthly || [])
          setChannelMetrics(channelData.channels || [])
        }
      )
      .catch((err) => {
        if (!active) return
        if (err.status === 401) {
          setAuth(null)
          return
        }
        console.error('Analytics loading failed:', err)
        setError('Unable to load analytics. Check your backend connection.')
      })

    return () => {
      active = false
    }
  }, [auth?.token])

  function handleAuthSuccess(nextAuth) {
    setError('')
    setSummary(null)
    setAuth(nextAuth)
  }

  function handleLogout() {
    clearAuth()
    setAuth(null)
    setError('')
    setSummary(null)
    setOrderMetrics(null)
    setProductMetrics(null)
    setCustomerMetrics(null)
    setMonthlyMetrics([])
    setChannelMetrics([])
  }

  if (!auth?.token) {
    return <LoginView onAuthSuccess={handleAuthSuccess} />
  }

  const loading = summary === null && !error

  const userInitial = (auth.user?.name || 'C').charAt(0).toUpperCase()

  const metrics = [
    {
      label: 'Total Revenue',
      value: summary
        ? `₹${Number(summary.revenue).toLocaleString('en-IN')}`
        : '—',
      note: 'Paid orders',
    },
    {
      label: 'Net Profit',
      value: summary
        ? `₹${Number(summary.net_profit).toLocaleString('en-IN')}`
        : '—',
      note: 'After recorded expenses',
    },
    {
      label: 'Paid Orders',
      value: orderMetrics
        ? Number(orderMetrics.total_orders ?? 0).toLocaleString('en-IN')
        : '—',
      note: 'Valid paid orders',
    },
    {
      label: 'Units Sold',
      value: productMetrics?.products
        ? productMetrics.products
            .reduce(
              (total, product) => total + Number(product.units_sold || 0),
              0
            )
            .toLocaleString('en-IN')
        : '—',
      note: 'Paid product units',
    },
  ]

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">C</div>
          <div>
            <h2>CreamOS</h2>
            <p>Business Intelligence</p>
          </div>
        </div>

        <p className="nav-heading">WORKSPACE</p>
        <nav>
          <a className="nav-item active" href="#overview">Overview</a>
          <a className="nav-item" href="#trends">Trends & Channels</a>
          <a className="nav-item" href="#sales">Sales Analytics</a>
          <a className="nav-item" href="#products">Products</a>
          <a className="nav-item" href="#customers">Customers</a>
        </nav>

        <div className="sidebar-footer">
          <span className="status-dot" />
          CreamXEmirates
          <small>JWT secured · PostgreSQL</small>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div>
            <p className="eyebrow">BUSINESS OVERVIEW</p>
            <h1>Welcome back, {auth.user?.name || 'Owner'}.</h1>
            <p className="subtitle">
              Here's how your business is performing across channels.
            </p>
          </div>
          <div className="topbar-actions">
            <div className="profile">
              <div className="profile-avatar">{userInitial}</div>
              <div>
                <strong>{auth.user?.name || 'Business Owner'}</strong>
                <span>{auth.user?.email || 'CreamXEmirates'}</span>
              </div>
            </div>
            <button
              type="button"
              className="btn-logout"
              onClick={handleLogout}
            >
              Sign out
            </button>
          </div>
        </header>

        <section className="section-heading">
          <div>
            <h2>Performance overview</h2>
            <p>Real-time profit & order metrics from PostgreSQL</p>
          </div>
          <span className="period-badge">All-time workspace data</span>
        </section>

        {loading && <p>Loading business analytics...</p>}
        {error && <p className="auth-error" role="alert">{error}</p>}

        <section className="metrics-grid">
          {metrics.map((metric) => (
            <article className="metric-card" key={metric.label}>
              <p>{metric.label}</p>
              <h3>{metric.value}</h3>
              <span>{metric.note}</span>
            </article>
          ))}
        </section>

        <AnalyticsCharts
          monthlyData={monthlyMetrics}
          channelData={channelMetrics}
        />

        <section className="content-grid">
          <article className="panel" id="sales">
            <div className="panel-heading">
              <div>
                <h2>Profit summary</h2>
                <p>Revenue after recorded costs</p>
              </div>
              <span className="panel-icon">₹</span>
            </div>

            <div className="profit-row">
              <span>Revenue</span>
              <strong>₹{Number(summary?.revenue ?? 0).toLocaleString('en-IN')}</strong>
            </div>

            <div className="profit-row">
              <span>Product costs</span>
              <strong>− ₹{Number(summary?.product_cost ?? 0).toLocaleString('en-IN')}</strong>
            </div>

            <div className="profit-row">
              <span>Shipping</span>
              <strong>− ₹{Number(summary?.shipping ?? 0).toLocaleString('en-IN')}</strong>
            </div>

            <div className="profit-row">
              <span>Advertising</span>
              <strong>− ₹{Number(summary?.ads ?? 0).toLocaleString('en-IN')}</strong>
            </div>

            <div className="profit-row">
              <span>Payment fees</span>
              <strong>− ₹{Number(summary?.payment_fees ?? 0).toLocaleString('en-IN')}</strong>
            </div>

            <div className="profit-total">
              <span>Net profit</span>
              <strong>₹{Number(summary?.net_profit ?? 0).toLocaleString('en-IN')}</strong>
            </div>
          </article>

          <article className="panel" id="products">
            <div className="panel-heading">
              <div>
                <h2>Product performance</h2>
                <p>Best-selling product</p>
              </div>
              <span className="panel-icon">↗</span>
            </div>

            <div className="product-card">
              <div className="product-icon">C</div>
              <div className="product-info">
                <strong>
                  {productMetrics?.products?.[0]?.product ?? 'No product data'}
                </strong>
                <span>
                  {productMetrics?.products?.[0]?.units_sold ?? 0} units sold
                </span>
              </div>
              <span className="product-revenue">
                ₹{Number(productMetrics?.products?.[0]?.revenue ?? 0).toLocaleString('en-IN')}
              </span>
            </div>

            <div className="margin-label">
              <span>Product margin</span>
              <strong>
                {Number(
                  productMetrics?.products?.[0]?.product_margin_percentage ?? 0
                ).toFixed(2)}%
              </strong>
            </div>

            <div className="progress-track">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(
                    100,
                    Math.max(
                      0,
                      Number(
                        productMetrics?.products?.[0]?.product_margin_percentage ?? 0
                      )
                    )
                  )}%`,
                }}
              />
            </div>

            <p className="footnote">
              Before shipping, advertising and payment fees.
            </p>
          </article>
        </section>

        <section className="panel customer-panel" id="customers">
          <div className="panel-heading">
            <div>
              <h2>Customer retention</h2>
              <p>Repeat purchasing in your current data</p>
            </div>
            <span className="retention-value">
              {Number(
                customerMetrics?.repeat_customer_rate_percentage ?? 0
              ).toFixed(0)}%
            </span>
          </div>

          <div className="retention-track">
            <div
              className="retention-fill"
              style={{
                width: `${Math.min(
                  100,
                  Math.max(
                    0,
                    Number(
                      customerMetrics?.repeat_customer_rate_percentage ?? 0
                    )
                  )
                )}%`,
              }}
            />
          </div>

          <div className="retention-footer">
            <span>
              {customerMetrics?.repeat_customers ?? 0} repeat customers
            </span>
            <span>
              {customerMetrics?.total_customers ?? 0} total customers
            </span>
          </div>
        </section>

        <footer>
          CreamOS · Built for smarter business decisions
          <span>FastAPI · PostgreSQL · React · Recharts</span>
        </footer>
      </main>
    </div>
  )
}

export default App
