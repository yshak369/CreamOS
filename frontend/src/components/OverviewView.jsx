import { useEffect, useState } from 'react'
import { fetchAnalytics } from '../api'
import {
  EMPTY,
  clampPercent,
  formatPercent,
  formatRupees,
} from '../format'
import { AnalyticsCharts } from './AnalyticsCharts'

function isoDaysAgo(days) {
  const d = new Date()
  d.setDate(d.getDate() - days)
  return d.toISOString().slice(0, 10)
}

export function OverviewView({ refreshTick, onUnauthorized, onNavigate }) {
  const [preset, setPreset] = useState('all')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const params = {
      start_date: startDate || undefined,
      end_date: endDate || undefined,
    }

    Promise.all([
      fetchAnalytics('/analytics/summary', params),
      fetchAnalytics('/analytics/orders', params),
      fetchAnalytics('/analytics/products', params),
      fetchAnalytics('/analytics/customer-retention', params),
      fetchAnalytics('/analytics/monthly', params),
      fetchAnalytics('/analytics/channel-profit', params),
    ])
      .then(
        ([
          summary,
          orders,
          products,
          retention,
          monthly,
          channels,
        ]) => {
          if (!active) return
          setError('')
          setData({
            summary,
            orders,
            products,
            retention,
            monthly: monthly.monthly || [],
            channels: channels.channels || [],
          })
        }
      )
      .catch((err) => {
        if (!active) return
        if (err.status === 401) {
          onUnauthorized()
          return
        }
        setError(err.message || 'Unable to load analytics.')
      })

    return () => {
      active = false
    }
  }, [startDate, endDate, refreshTick, onUnauthorized])

  function applyPreset(nextPreset) {
    setPreset(nextPreset)
    setError('')
    setData(null)
    if (nextPreset === 'all') {
      setStartDate('')
      setEndDate('')
    } else if (nextPreset === '30d') {
      setStartDate(isoDaysAgo(30))
      setEndDate(isoDaysAgo(0))
    } else if (nextPreset === '90d') {
      setStartDate(isoDaysAgo(90))
      setEndDate(isoDaysAgo(0))
    } else if (nextPreset === '180d') {
      setStartDate(isoDaysAgo(180))
      setEndDate(isoDaysAgo(0))
    }
  }

  function handleCustomDate(which, value) {
    setPreset('custom')
    setError('')
    setData(null)
    if (which === 'start') setStartDate(value)
    else setEndDate(value)
  }

  const loading = data === null && !error
  const summary = data?.summary
  const orderMetrics = data?.orders
  const productMetrics = data?.products
  const customerMetrics = data?.retention
  const topProduct = productMetrics?.products?.[0]
  const hasProducts = (productMetrics?.products?.length ?? 0) > 0

  const metrics = [
    {
      label: 'Total Revenue',
      value: formatRupees(summary?.revenue),
      note: 'Paid non-returned orders',
    },
    {
      label: 'Net Profit',
      value: formatRupees(summary?.net_profit),
      note: 'After COGS, ads, fees & RTO',
    },
    {
      label: 'Paid Orders',
      value: orderMetrics
        ? Number(orderMetrics.total_orders ?? 0).toLocaleString('en-IN')
        : EMPTY,
      note: orderMetrics
        ? `Avg order ${formatRupees(orderMetrics.average_order_value)}`
        : 'Valid paid orders',
    },
    {
      label: 'Units Sold',
      value: productMetrics?.products
        ? productMetrics.products
            .reduce((sum, p) => sum + Number(p.units_sold || 0), 0)
            .toLocaleString('en-IN')
        : EMPTY,
      note: `${summary?.returned_orders ?? 0} returned / RTO orders`,
    },
  ]

  const costRows = [
    ['Product costs', summary?.product_cost],
    ['Shipping', summary?.shipping],
    ['Payment fees', summary?.payment_fees],
    ['Advertising', summary?.ads],
    ['Other expenses', summary?.other_expenses],
    ['Returns (RTO) shipping', summary?.return_shipping_loss],
  ]

  return (
    <>
      <section className="section-heading">
        <div>
          <h2>Performance overview</h2>
          <p>Live profit and order metrics from PostgreSQL</p>
        </div>

        <div className="filter-bar">
          <div className="preset-group" role="group" aria-label="Date range">
            {[
              ['all', 'All time'],
              ['30d', '30D'],
              ['90d', '90D'],
              ['180d', '6M'],
            ].map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`chip-btn ${preset === key ? 'active' : ''}`}
                onClick={() => applyPreset(key)}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="date-inputs">
            <input
              type="date"
              aria-label="Start date"
              value={startDate}
              onChange={(e) => handleCustomDate('start', e.target.value)}
            />
            <span className="date-sep">to</span>
            <input
              type="date"
              aria-label="End date"
              value={endDate}
              onChange={(e) => handleCustomDate('end', e.target.value)}
            />
          </div>
        </div>
      </section>

      {loading && <p className="status-message">Loading business analytics...</p>}
      {error && (
        <p className="status-message status-error" role="alert">
          {error}
        </p>
      )}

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
        monthlyData={data?.monthly || []}
        channelData={data?.channels || []}
      />

      <section className="content-grid">
        <article className="panel">
          <div className="panel-heading">
            <div>
              <h2>Profit summary</h2>
              <p>Revenue after every recorded cost</p>
            </div>
            <span className="panel-icon">₹</span>
          </div>

          <div className="profit-row">
            <span>Revenue</span>
            <strong>{formatRupees(summary?.revenue)}</strong>
          </div>

          {costRows.map(([label, value]) => (
            <div className="profit-row" key={label}>
              <span>{label}</span>
              <strong>
                {summary ? `− ${formatRupees(value ?? 0)}` : EMPTY}
              </strong>
            </div>
          ))}

          <div className="profit-total">
            <span>Net profit</span>
            <strong>{formatRupees(summary?.net_profit)}</strong>
          </div>
        </article>

        <article className="panel">
          <div className="panel-heading">
            <div>
              <h2>Product performance</h2>
              <p>Top product by revenue</p>
            </div>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => onNavigate('products')}
            >
              View all →
            </button>
          </div>

          <div className="product-card">
            <div className="product-icon">
              {topProduct?.product?.[0]?.toUpperCase() ?? 'C'}
            </div>
            <div className="product-info">
              <strong>
                {topProduct?.product ??
                  (loading
                    ? 'Loading...'
                    : productMetrics && !hasProducts
                      ? 'No paid sales in range'
                      : EMPTY)}
              </strong>
              <span>
                {topProduct ? `${topProduct.units_sold} units sold` : EMPTY}
              </span>
            </div>
            <span className="product-revenue">
              {formatRupees(topProduct?.revenue)}
            </span>
          </div>

          <div className="margin-label">
            <span>Product margin</span>
            <strong>{formatPercent(topProduct?.product_margin_percentage)}</strong>
          </div>

          <div className="progress-track">
            <div
              className="progress-fill"
              style={{
                width: `${clampPercent(topProduct?.product_margin_percentage)}%`,
              }}
            />
          </div>

          <p className="footnote">
            Before shipping, advertising and payment fees.
          </p>
        </article>
      </section>

      <section className="panel customer-panel">
        <div className="panel-heading">
          <div>
            <h2>Customer retention</h2>
            <p>Repeat purchasing in the selected period</p>
          </div>
          <span className="retention-value">
            {formatPercent(customerMetrics?.repeat_customer_rate_percentage, 0)}
          </span>
        </div>

        <div className="retention-track">
          <div
            className="retention-fill"
            style={{
              width: `${clampPercent(
                customerMetrics?.repeat_customer_rate_percentage
              )}%`,
            }}
          />
        </div>

        <div className="retention-footer">
          <span>
            {customerMetrics?.repeat_customers ?? EMPTY} repeat customers
          </span>
          <span>
            {customerMetrics?.total_customers ?? EMPTY} total customers
          </span>
        </div>
      </section>
    </>
  )
}
