import { useState, useCallback } from 'react'
import {
  getPortfolio, getPositions, syncPortfolio, getChartData,
  getMarketStatus, getTrades,
} from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Layout from '../components/Layout.jsx'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import ApprovalsPanel from '../components/ApprovalsPanel.jsx'

const TABS = ['Overview', 'Trade History', 'Approvals']

function fmt(n) {
  return n == null ? '—' : `$${Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}
function pct(n) {
  if (n == null) return '—'
  const v = Number(n)
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`
}

function StatCard({ label, value, sub }) {
  return (
    <div className="bg-dk-surface rounded-xl border border-dk-border p-5">
      <p className="text-xs font-medium text-dk-muted uppercase tracking-wide">{label}</p>
      <p className="mt-1 text-xl font-mono font-semibold text-dk-text">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-dk-dim font-mono">{sub}</p>}
    </div>
  )
}

// ── Overview tab ─────────────────────────────────────────────────────────────
function OverviewTab() {
  const fetchPortfolio    = useCallback(() => getPortfolio(), [])
  const fetchPositions    = useCallback(() => getPositions(), [])
  const fetchChart        = useCallback(() => getChartData(), [])
  const fetchMarketStatus = useCallback(() => getMarketStatus(), [])

  const { data: portfolio, loading: pLoading, error: pError, refresh: pRefresh } = usePolling(fetchPortfolio, 60_000)
  const { data: positions, loading: posLoading, error: posError, refresh: posRefresh } = usePolling(fetchPositions, 60_000)
  const { data: chartData, refresh: chartRefresh } = usePolling(fetchChart, 60_000)
  const { data: marketStatus } = usePolling(fetchMarketStatus, 60_000)

  const handleSync = async () => {
    try {
      await syncPortfolio()
      pRefresh()
      posRefresh()
      chartRefresh()
    } catch (err) {
      alert(err.message)
    }
  }

  if (pLoading) return <Spinner className="mt-8" />
  if (pError)   return <ErrorMessage message={pError} onRetry={pRefresh} className="mt-4" />

  const hasTradeHistory = chartData && chartData.length > 1
  const pnl = portfolio && hasTradeHistory
    ? Number(portfolio.total_value) - Number(portfolio.starting_capital)
    : 0
  const pnlPct = portfolio && hasTradeHistory && Number(portfolio.starting_capital) > 0
    ? (pnl / Number(portfolio.starting_capital)) * 100
    : 0

  return (
    <div>
      <div className="flex justify-end mb-4">
        <button
          onClick={handleSync}
          className="text-xs px-3 py-1.5 rounded border border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted transition-colors"
        >
          Sync
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-8">
        <StatCard label="Total Value"      value={fmt(portfolio?.total_value)} />
        <StatCard label="Cash"             value={fmt(portfolio?.current_cash)} />
        <StatCard label="P&L"              value={fmt(pnl)} sub={pct(pnlPct)} />
        <StatCard label="Starting Capital" value={fmt(portfolio?.starting_capital)} />
        <StatCard label="Bot Capital"      value={fmt(portfolio?.botconfig?.allocated_capital)} sub="allocated" />
      </div>

      <h3 className="text-sm font-medium text-dk-muted mb-3 uppercase tracking-wide">Open Positions</h3>
      {posLoading ? (
        <Spinner />
      ) : posError ? (
        <ErrorMessage message={posError} onRetry={posRefresh} />
      ) : !positions?.length ? (
        <p className="text-sm text-dk-muted">No open positions.</p>
      ) : (
        <div className="bg-dk-surface rounded-xl border border-dk-border overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-dk-surface2 border-b border-dk-border">
              <tr>
                {['Symbol', 'Qty', 'Avg Entry', 'Current', 'Market Value', 'Unrealized P&L', 'Side'].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-medium text-dk-muted uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-dk-border">
              {positions.map((pos) => (
                <tr key={pos.symbol} className="hover:bg-dk-surface2 transition-colors">
                  <td className="px-4 py-3 font-mono font-medium text-dk-text">{pos.symbol}</td>
                  <td className="px-4 py-3 font-mono text-dk-muted">{pos.qty}</td>
                  <td className="px-4 py-3 font-mono text-dk-muted">{fmt(pos.avg_entry_price)}</td>
                  <td className="px-4 py-3 font-mono text-dk-muted">{fmt(pos.current_price)}</td>
                  <td className="px-4 py-3 font-mono text-dk-muted">{fmt(pos.market_value)}</td>
                  <td className={`px-4 py-3 font-mono font-medium ${Number(pos.unrealized_pl) >= 0 ? 'text-dk-gain' : 'text-dk-loss'}`}>
                    {fmt(pos.unrealized_pl)}
                  </td>
                  <td className="px-4 py-3 text-dk-muted capitalize">{pos.side}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ── Trade History tab ─────────────────────────────────────────────────────────
function TradesTab() {
  const [page, setPage] = useState(1)
  const fetchTrades = useCallback(() => getTrades(page), [page])
  const { data, loading, error, refresh } = usePolling(fetchTrades, 60_000)

  if (loading) return <Spinner className="mt-8" />
  if (error)   return <ErrorMessage message={error} onRetry={refresh} className="mt-4" />

  const list       = data?.results ?? []
  const count      = data?.count ?? 0
  const hasNext    = !!data?.next
  const hasPrev    = !!data?.previous
  const totalPages = Math.ceil(count / 20)

  if (!list.length) return <p className="text-sm text-dk-muted mt-4">No trades yet.</p>

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <span className="text-xs text-dk-dim font-mono">{count} total trades</span>
      </div>
      <div className="bg-dk-surface rounded-xl border border-dk-border overflow-hidden mb-4">
        <table className="w-full text-sm">
          <thead className="bg-dk-surface2 border-b border-dk-border">
            <tr>
              {['Time', 'Ticker', 'Action', 'Qty', 'Price', 'Total', 'Auto'].map((h) => (
                <th key={h} className="px-4 py-3 text-left text-xs font-medium text-dk-muted uppercase tracking-wide">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-dk-border">
            {list.map((t) => (
              <tr key={t.id} className="hover:bg-dk-surface2 transition-colors">
                <td className="px-4 py-3 font-mono text-dk-dim text-xs whitespace-nowrap">
                  {new Date(t.executed_at).toLocaleString()}
                </td>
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
                <td className="px-4 py-3 font-mono text-dk-muted">{fmt(t.quantity * t.price_at_execution)}</td>
                <td className="px-4 py-3 text-dk-dim text-xs">{t.was_auto_approved ? 'Yes' : 'No'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between text-xs text-dk-dim font-mono">
        <span>Page {page} of {totalPages}</span>
        <div className="flex gap-2">
          <button
            onClick={() => setPage((p) => p - 1)}
            disabled={!hasPrev}
            className="px-3 py-1.5 rounded border border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            Previous
          </button>
          <button
            onClick={() => setPage((p) => p + 1)}
            disabled={!hasNext}
            className="px-3 py-1.5 rounded border border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Approvals tab ─────────────────────────────────────────────────────────────
function ApprovalsTab() {
  return <div className="mt-4"><ApprovalsPanel /></div>
}

// ── Main Portfolio page ───────────────────────────────────────────────────────
export default function Portfolio() {
  const [tab, setTab] = useState('Overview')

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold text-dk-text">Portfolio</h1>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 mb-6 border-b border-dk-border">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px ${
              tab === t
                ? 'text-dk-accent border-dk-accent'
                : 'text-dk-muted border-transparent hover:text-dk-text'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === 'Overview'      && <OverviewTab />}
      {tab === 'Trade History' && <TradesTab />}
      {tab === 'Approvals'     && <ApprovalsTab />}
    </Layout>
  )
}
