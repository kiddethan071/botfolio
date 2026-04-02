import { useState, useEffect, useRef } from 'react'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
} from 'recharts'
import { getWatchlistPrices } from '../api/index.js'
import Spinner from './Spinner.jsx'

const PERIODS = ['1D', '1W', '1M', '3M']

function formatLabel(isoString, period) {
  const d = new Date(isoString)
  if (period === '1D') {
    return d.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'America/New_York',
    })
  }
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-dk-surface border border-dk-border rounded px-2 py-1.5 text-xs">
      <p className="text-dk-muted mb-0.5">{label}</p>
      <p className="font-mono font-medium text-dk-text">
        ${Number(payload[0].value).toFixed(2)}
      </p>
    </div>
  )
}

function ChartCard({ chart, period, marketOpen }) {
  const isUp = chart.change_pct == null ? true : chart.change_pct >= 0
  const lineColor = isUp ? '#00C853' : '#FF1744'

  const header = (
    <div className="flex items-start justify-between mb-3">
      <div>
        <p className="text-sm font-semibold text-dk-text font-mono">{chart.ticker}</p>
        {!marketOpen && (
          <p className="text-xs text-dk-dim mt-0.5">Market closed — last available data</p>
        )}
      </div>
      {chart.current_price != null && (
        <div className="text-right">
          <p className="text-sm font-mono font-semibold text-dk-text">
            ${chart.current_price.toFixed(2)}
          </p>
          <p className={`text-xs font-mono font-medium ${isUp ? 'text-dk-gain' : 'text-dk-loss'}`}>
            {isUp ? '+' : ''}{chart.change_pct.toFixed(2)}%
          </p>
        </div>
      )}
    </div>
  )

  if (!chart.bars.length) {
    return (
      <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
        {header}
        <div className="flex items-center justify-center h-28 text-xs text-dk-dim">
          No data available for {chart.ticker}
        </div>
      </div>
    )
  }

  const formatted = chart.bars.map((b) => ({
    label: formatLabel(b.t, period),
    c: b.c,
  }))

  return (
    <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
      {header}
      <ResponsiveContainer width="100%" height={130}>
        <LineChart data={formatted} margin={{ top: 2, right: 2, left: 2, bottom: 0 }}>
          <XAxis dataKey="label" hide />
          <YAxis hide domain={['auto', 'auto']} />
          <Tooltip
            content={<ChartTooltip />}
            wrapperStyle={{ transition: 'none', animation: 'tooltip-fade-in 100ms ease' }}
          />
          <Line
            type="monotone"
            dataKey="c"
            stroke={lineColor}
            strokeWidth={1.5}
            dot={false}
            activeDot={{ r: 3, strokeWidth: 0, fill: lineColor }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function WatchlistCharts() {
  const [period, setPeriod] = useState('1D')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const timerRef = useRef(null)

  useEffect(() => {
    let cancelled = false

    const fetchData = async (isBackground = false) => {
      if (!isBackground) setLoading(data === null)
      setError(null)
      try {
        const result = await getWatchlistPrices(period)
        if (!cancelled) {
          setData(result)
          setLoading(false)
          if (!isBackground && result.market_open && !timerRef.current) {
            timerRef.current = setInterval(() => fetchData(true), 60_000)
          }
        }
      } catch (err) {
        if (!cancelled) {
          if (err.status === 404) {
            setData({ market_open: false, period, charts: [] })
          } else {
            setError(err.message ?? 'Failed to load watchlist prices')
          }
          setLoading(false)
        }
      }
    }

    fetchData()

    return () => {
      cancelled = true
      clearInterval(timerRef.current)
      timerRef.current = null
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period])

  if (!loading && !error && data?.charts?.length === 0) return null

  return (
    <div className="mt-8">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-base font-medium text-dk-text">Watchlist Charts</h2>
        <div className="flex gap-1">
          {PERIODS.map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={`px-3 py-1 rounded text-xs font-mono font-medium transition-colors ${
                period === p
                  ? 'bg-dk-accent text-white'
                  : 'bg-dk-surface2 text-dk-muted hover:bg-dk-border hover:text-dk-text'
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {loading && data === null ? (
        <Spinner className="mt-4" />
      ) : error ? (
        <p className="text-sm text-dk-loss">{error}</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {data.charts.map((chart) => (
            <ChartCard
              key={chart.ticker}
              chart={chart}
              period={period}
              marketOpen={data.market_open}
            />
          ))}
        </div>
      )}
    </div>
  )
}
