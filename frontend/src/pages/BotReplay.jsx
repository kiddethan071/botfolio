import { useState, useCallback, useEffect } from 'react'
import {
  startBacktest, getActiveBacktest, getAllBacktests,
  pauseBacktest, resumeBacktest, stopBacktest, getBacktestResults,
  setBacktestSpeed,
} from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Layout from '../components/Layout.jsx'
import PortfolioChart from '../components/PortfolioChart.jsx'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'

function fmt(n) {
  return n == null ? '—' : `$${Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

function StatusBadge({ status }) {
  const styles = {
    running:   'bg-dk-gain/10 text-dk-gain',
    paused:    'bg-amber-400/10 text-amber-400',
    completed: 'bg-dk-accent/10 text-dk-accent',
    stopped:   'bg-dk-surface2 text-dk-muted',
  }
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${styles[status] ?? styles.stopped}`}>
      {status}
    </span>
  )
}

const SPEED_OPTIONS = ['1x', '5x', '10x', 'Max']

function SpeedControl({ value, onChange }) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-xs text-dk-dim font-medium mr-1">Speed</span>
      {SPEED_OPTIONS.map((opt) => {
        const val = opt.toLowerCase()
        const active = value === val
        return (
          <button
            key={opt}
            type="button"
            onClick={() => onChange(val)}
            className={`px-2.5 py-1 rounded text-xs font-mono font-medium border transition-colors ${
              active
                ? 'border-dk-accent text-dk-accent bg-dk-accent/10'
                : 'border-dk-border text-dk-dim hover:text-dk-muted hover:border-dk-muted'
            }`}
          >
            {opt}
          </button>
        )
      })}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Results view — full backtest results with chart + trades table
// ---------------------------------------------------------------------------
function ResultsView({ id, onBack }) {
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    setLoading(true)
    getBacktestResults(id)
      .then(setResults)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <Spinner className="mt-16" />
  if (error) return <ErrorMessage message={error} />

  const pnl = Number(results.ending_value) - Number(results.starting_capital)
  const pnlPositive = pnl >= 0

  return (
    <div>
      <button
        onClick={onBack}
        className="text-sm text-dk-muted hover:text-dk-text transition-colors mb-6 flex items-center gap-1"
      >
        ← Back
      </button>

      <div className="flex items-center gap-3 mb-6">
        <h2 className="text-xl font-semibold text-dk-text">
          {results.start_date} → {results.end_date}
        </h2>
        <StatusBadge status={results.status} />
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-8">
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Total Return</p>
          <p className={`mt-1 text-xl font-mono font-semibold ${pnlPositive ? 'text-dk-gain' : 'text-dk-loss'}`}>
            {pnlPositive ? '+' : ''}{results.total_return_pct.toFixed(2)}%
          </p>
          <p className={`text-xs font-mono mt-0.5 ${pnlPositive ? 'text-dk-gain' : 'text-dk-loss'}`}>
            {pnlPositive ? '+' : ''}{fmt(pnl)}
          </p>
        </div>
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Starting Capital</p>
          <p className="mt-1 text-xl font-mono font-semibold text-dk-text">{fmt(results.starting_capital)}</p>
        </div>
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Ending Value</p>
          <p className="mt-1 text-xl font-mono font-semibold text-dk-text">{fmt(results.ending_value)}</p>
        </div>
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Trades</p>
          <p className="mt-1 text-xl font-mono font-semibold text-dk-text">{results.trade_count}</p>
          <p className="text-xs text-dk-dim font-mono mt-0.5">
            {results.strategy?.replace(/_/g, ' ')} · {results.risk_level}
          </p>
        </div>
      </div>

      {results.chart_data?.length > 1 && (
        <div className="bg-dk-surface border border-dk-border rounded-xl p-5 mb-8">
          <h3 className="text-xs font-medium text-dk-muted uppercase tracking-wider mb-4">
            Portfolio Value Over Time
          </h3>
          <PortfolioChart data={results.chart_data} />
        </div>
      )}

      {results.trades?.length > 0 ? (
        <div className="bg-dk-surface border border-dk-border rounded-xl overflow-hidden">
          <div className="px-5 py-4 border-b border-dk-border">
            <h3 className="text-sm font-medium text-dk-text">Simulated Trades</h3>
          </div>
          <table className="w-full text-sm">
            <thead className="bg-dk-surface2 border-b border-dk-border">
              <tr>
                {['Date', 'Ticker', 'Action', 'Qty', 'Price', 'Total', 'Confidence'].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-medium text-dk-muted uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-dk-border">
              {results.trades.map((t) => (
                <tr key={t.id} className="hover:bg-dk-surface2 transition-colors">
                  <td className="px-4 py-3 font-mono text-dk-dim text-xs">{t.simulated_date}</td>
                  <td className="px-4 py-3 font-mono font-medium text-dk-text">{t.ticker}</td>
                  <td className="px-4 py-3">
                    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                      t.action === 'buy' ? 'bg-dk-gain/10 text-dk-gain' : 'bg-dk-loss/10 text-dk-loss'
                    }`}>
                      {t.action.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-dk-muted">{t.quantity}</td>
                  <td className="px-4 py-3 font-mono text-dk-muted">{fmt(t.price_at_execution)}</td>
                  <td className="px-4 py-3 font-mono text-dk-muted">
                    {fmt(Number(t.quantity) * Number(t.price_at_execution))}
                  </td>
                  <td className="px-4 py-3 text-dk-dim text-xs capitalize">{t.confidence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-dk-muted mt-4">No trades were made during this simulation.</p>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Active replay view — shows progress while a backtest is running/paused
// ---------------------------------------------------------------------------
function ActiveReplayView({ backtest, onRefresh }) {
  const [toggling, setToggling] = useState(false)
  const [stopping, setStopping] = useState(false)
  const [speed, setSpeed] = useState(backtest.speed ?? 'max')

  const handleSpeedChange = async (val) => {
    setSpeed(val)
    try {
      await setBacktestSpeed(val)
    } catch (err) {
      alert(err.message)
    }
  }

  const start = new Date(backtest.start_date)
  const end = new Date(backtest.end_date)
  const current = new Date(backtest.simulated_date)
  const totalMs = Math.max(end - start, 1)
  const doneMs = Math.max(current - start, 0)
  const progressPct = Math.min(Math.round((doneMs / totalMs) * 100), 100)

  const isRunning = backtest.status === 'running'

  const handleTogglePause = async () => {
    setToggling(true)
    try {
      isRunning ? await pauseBacktest() : await resumeBacktest()
      onRefresh()
    } catch (err) {
      alert(err.message)
    } finally {
      setToggling(false)
    }
  }

  const handleStop = async () => {
    if (!window.confirm('Stop the simulation? Partial results will be saved.')) return
    setStopping(true)
    try {
      await stopBacktest()
      onRefresh()
    } catch (err) {
      alert(err.message)
    } finally {
      setStopping(false)
    }
  }

  const pnl = Number(backtest.total_value) - Number(backtest.starting_capital)
  const pnlPct = Number(backtest.starting_capital) > 0
    ? (pnl / Number(backtest.starting_capital)) * 100
    : 0

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold text-dk-text">Bot Replay</h1>
          <p className="text-xs text-dk-dim font-mono mt-0.5">
            {backtest.start_date} → {backtest.end_date}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleTogglePause}
            disabled={toggling}
            className="px-3 py-1.5 text-sm rounded border border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted disabled:opacity-50 transition-colors"
          >
            {toggling ? '…' : isRunning ? 'Pause' : 'Resume'}
          </button>
          <button
            onClick={handleStop}
            disabled={stopping}
            className="px-3 py-1.5 text-sm rounded border border-dk-loss/50 text-dk-loss hover:bg-dk-loss/10 disabled:opacity-50 transition-colors"
          >
            {stopping ? '…' : 'Stop'}
          </button>
        </div>
      </div>

      <div className="bg-dk-surface border border-dk-border rounded-xl p-5 mb-6">
        <div className="flex items-center gap-3 mb-4">
          <StatusBadge status={backtest.status} />
          <span className="text-xs text-dk-dim font-mono">
            strategy: <span className="text-dk-muted">{backtest.strategy_snapshot?.replace(/_/g, ' ')}</span>
            {' · '}risk: <span className="text-dk-muted">{backtest.risk_level_snapshot}</span>
          </span>
        </div>

        <div className="mb-2 flex items-center justify-between text-xs font-mono text-dk-dim">
          <span>Simulating <span className="text-dk-muted">{backtest.simulated_date}</span></span>
          <span>{progressPct}%</span>
        </div>
        <div className="h-2 bg-dk-surface2 rounded-full overflow-hidden">
          <div
            className="h-full bg-dk-accent rounded-full transition-all duration-500"
            style={{ width: `${progressPct}%` }}
          />
        </div>
        <div className="mt-2 flex items-center justify-between text-xs text-dk-dim font-mono">
          <span>{backtest.start_date}</span>
          <span>{backtest.end_date}</span>
        </div>
        <div className="mt-4 pt-4 border-t border-dk-border">
          <SpeedControl value={speed} onChange={handleSpeedChange} />
        </div>
      </div>

      <div className="grid grid-cols-3 gap-3 mb-6">
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Starting Capital</p>
          <p className="mt-1 text-lg font-mono font-semibold text-dk-text">{fmt(backtest.starting_capital)}</p>
        </div>
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Current Value</p>
          <p className="mt-1 text-lg font-mono font-semibold text-dk-text">{fmt(backtest.total_value)}</p>
        </div>
        <div className="bg-dk-surface rounded-xl border border-dk-border p-4">
          <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">Simulated P&L</p>
          <p className={`mt-1 text-lg font-mono font-semibold ${pnl >= 0 ? 'text-dk-gain' : 'text-dk-loss'}`}>
            {pnl >= 0 ? '+' : ''}{fmt(pnl)}
          </p>
          <p className={`text-xs font-mono mt-0.5 ${pnl >= 0 ? 'text-dk-gain' : 'text-dk-loss'}`}>
            {pnl >= 0 ? '+' : ''}{pnlPct.toFixed(2)}%
          </p>
        </div>
      </div>

      <p className="text-xs text-dk-dim">
        {isRunning
          ? 'The bot is cycling through historical data. Updates appear as each simulated day completes.'
          : 'Simulation paused. Resume to continue cycling through the remaining date range.'}
      </p>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Setup view — date range form + past runs history
// ---------------------------------------------------------------------------
function SetupView({ onStart, onViewResult }) {
  const [form, setForm] = useState({ start_date: '', end_date: '' })
  const [speed, setSpeed] = useState('max')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  const fetchHistory = useCallback(() => getAllBacktests(), [])
  const { data: history } = usePolling(fetchHistory, 30_000)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!form.start_date || !form.end_date) return
    setSubmitting(true)
    setError(null)
    try {
      await startBacktest(form.start_date, form.end_date, speed)
      onStart()
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const completedRuns = (history ?? []).filter(
    (b) => b.status === 'completed' || b.status === 'stopped'
  )

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl font-semibold text-dk-text">Bot Replay</h1>
        <p className="text-sm text-dk-muted mt-1">
          Run the AI bot against a historical date range using real Alpaca market data.
          Decisions are simulated — no paper orders are placed.
        </p>
      </div>

      <div className="bg-dk-surface border border-dk-border rounded-xl p-6 max-w-md mb-8">
        <h2 className="text-xs font-semibold text-dk-muted uppercase tracking-wider mb-4">
          New Simulation
        </h2>

        {error && <ErrorMessage message={error} className="mb-4" />}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-dk-muted mb-1">Start Date</label>
              <input
                type="date"
                required
                value={form.start_date}
                onChange={(e) => setForm((p) => ({ ...p, start_date: e.target.value }))}
                className="w-full rounded-md border border-dk-border bg-dk-surface2 text-dk-text px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-dk-accent"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-dk-muted mb-1">End Date</label>
              <input
                type="date"
                required
                value={form.end_date}
                onChange={(e) => setForm((p) => ({ ...p, end_date: e.target.value }))}
                className="w-full rounded-md border border-dk-border bg-dk-surface2 text-dk-text px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-dk-accent"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-dk-muted mb-2">Simulation Speed</label>
            <SpeedControl value={speed} onChange={setSpeed} />
          </div>
          <p className="text-xs text-dk-dim">
            Uses your current strategy and watchlist. Alpaca API keys must be
            configured in Settings.
          </p>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md border border-dk-accent/60 text-dk-accent px-4 py-2 text-sm font-medium hover:bg-dk-accent/10 disabled:opacity-50 transition-colors"
          >
            {submitting ? 'Starting…' : 'Run Simulation'}
          </button>
        </form>
      </div>

      {completedRuns.length > 0 && (
        <div>
          <h2 className="text-sm font-medium text-dk-muted uppercase tracking-wide mb-3">
            Past Runs
          </h2>
          <div className="space-y-2">
            {completedRuns.map((b) => {
              const pnl = Number(b.total_value) - Number(b.starting_capital)
              const pnlPct = Number(b.starting_capital) > 0
                ? (pnl / Number(b.starting_capital)) * 100
                : 0
              return (
                <button
                  key={b.id}
                  onClick={() => onViewResult(b.id)}
                  className="w-full bg-dk-surface border border-dk-border rounded-xl px-5 py-4 flex items-center justify-between hover:border-dk-muted transition-colors text-left"
                >
                  <div>
                    <p className="text-sm font-mono text-dk-text">
                      {b.start_date} → {b.end_date}
                    </p>
                    <p className="text-xs text-dk-dim font-mono mt-0.5">
                      {b.strategy_snapshot?.replace(/_/g, ' ')} · {b.risk_level_snapshot}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-sm font-mono font-medium ${pnl >= 0 ? 'text-dk-gain' : 'text-dk-loss'}`}>
                      {pnl >= 0 ? '+' : ''}{pnlPct.toFixed(2)}%
                    </span>
                    <StatusBadge status={b.status} />
                  </div>
                </button>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main BotReplay page
// ---------------------------------------------------------------------------
export default function BotReplay() {
  const fetchActive = useCallback(() => getActiveBacktest(), [])
  const { data: active, loading, error, refresh } = usePolling(fetchActive, 5_000)

  const [viewingResult, setViewingResult] = useState(null)

  if (loading) return <Layout><Spinner className="mt-16" /></Layout>
  if (error)   return <Layout><ErrorMessage message={error} /></Layout>

  if (viewingResult) {
    return (
      <Layout>
        <ResultsView id={viewingResult} onBack={() => setViewingResult(null)} />
      </Layout>
    )
  }

  if (active) {
    return (
      <Layout>
        <ActiveReplayView backtest={active} onRefresh={refresh} />
      </Layout>
    )
  }

  return (
    <Layout>
      <SetupView onStart={refresh} onViewResult={setViewingResult} />
    </Layout>
  )
}
