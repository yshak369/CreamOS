import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatRupees } from '../format'

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload || payload.length === 0) return null
  const row = payload[0]?.payload

  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{label}</p>
      {payload.map((entry) => (
        <div className="chart-tooltip-row" key={entry.dataKey}>
          <span style={{ color: entry.color }}>{entry.name}:</span>
          <strong>{formatRupees(entry.value)}</strong>
        </div>
      ))}
      {row?.return_rate_percentage !== undefined && (
        <div className="chart-tooltip-row chart-tooltip-meta">
          <span>Return rate:</span>
          <strong>
            {Number(row.return_rate_percentage).toFixed(1)}% ({row.returned_orders ?? 0} RTO)
          </strong>
        </div>
      )}
    </div>
  )
}

export function AnalyticsCharts({ monthlyData, channelData }) {
  const orderedMonthly = [...(monthlyData || [])].sort((a, b) =>
    a.month.localeCompare(b.month)
  )

  return (
    <section className="charts-grid" id="trends">
      <article className="panel chart-panel">
        <div className="panel-heading">
          <div>
            <h2>Monthly revenue vs. net profit</h2>
            <p>Revenue compared with net profit after COGS, shipping, ads, fees & RTO</p>
          </div>
          <span className="panel-icon">∿</span>
        </div>

        {orderedMonthly.length === 0 ? (
          <p className="chart-empty">No monthly analytics in this date range.</p>
        ) : (
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart
                data={orderedMonthly}
                margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.02} />
                  </linearGradient>
                  <linearGradient id="profitFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#a3e635" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#a3e635" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#222e46" />
                <XAxis dataKey="month" stroke="#8491a9" fontSize={11} />
                <YAxis
                  stroke="#8491a9"
                  fontSize={11}
                  tickFormatter={(v) => `₹${Math.round(v / 1000)}k`}
                />
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12, color: '#9ca8bc' }} />
                <Area
                  type="monotone"
                  dataKey="revenue"
                  name="Revenue"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  fill="url(#revenueFill)"
                />
                <Area
                  type="monotone"
                  dataKey="net_profit"
                  name="Net Profit"
                  stroke="#a3e635"
                  strokeWidth={2}
                  fill="url(#profitFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </article>

      <article className="panel chart-panel">
        <div className="panel-heading">
          <div>
            <h2>Channel performance</h2>
            <p>Revenue and profit before ads by sales channel (incl. RTO impact)</p>
          </div>
          <span className="panel-icon">▤</span>
        </div>

        {!channelData || channelData.length === 0 ? (
          <p className="chart-empty">No channel metrics in this date range.</p>
        ) : (
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart
                data={channelData}
                margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#222e46" />
                <XAxis dataKey="source" stroke="#8491a9" fontSize={11} />
                <YAxis
                  stroke="#8491a9"
                  fontSize={11}
                  tickFormatter={(v) => `₹${Math.round(v / 1000)}k`}
                />
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12, color: '#9ca8bc' }} />
                <Bar
                  dataKey="revenue"
                  name="Revenue"
                  fill="#38bdf8"
                  radius={[6, 6, 0, 0]}
                />
                <Bar
                  dataKey="profit_before_ads"
                  name="Profit Before Ads"
                  fill="#a3e635"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </article>
    </section>
  )
}
