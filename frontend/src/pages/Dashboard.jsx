import { useCallback } from 'react'
import { getPortfolio, getPositions, syncPortfolio, getChartData, getMarketStatus } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Layout from '../components/Layout.jsx'
import PortfolioChart from '../components/PortfolioChart.jsx'
import Mascot from '../components/Mascot.jsx'
import WatchlistCharts from '../components/WatchlistCharts.jsx'

function StatCard({ label, value, sub }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5">
      <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-slate-400">{sub}</p>}
    </div>
  )
}

function fmt(n) {
  return n == null ? '—' : `$${Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

function pct(n) {
  if (n == null) return '—'
  const v = Number(n)
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`
}

export default function Dashboard() {
  const fetchPortfolio = useCallback(() => getPortfolio(), [])
  const fetchPositions = useCallback(() => getPositions(), [])
  const fetchChart = useCallback(() => getChartData(), [])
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

  if (pLoading) return <Layout><Spinner className="mt-16" /></Layout>
  if (pError) return <Layout><ErrorMessage message={pError} onRetry={pRefresh} /></Layout>

  // Only calculate P&L once there is trade history (chartData has more than the
  // initial starting-capital point). Before any trades the values are $0 / +0.00%
  // rather than a misleading number derived from an unsynced total_value.
  const hasTradeHistory = chartData && chartData.length > 1
  const pnl = portfolio && hasTradeHistory
    ? (Number(portfolio.total_value) - Number(portfolio.starting_capital))
    : 0
  const pnlPct = portfolio && hasTradeHistory && Number(portfolio.starting_capital) > 0
    ? (pnl / Number(portfolio.starting_capital)) * 100
    : 0

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold text-slate-900">Dashboard</h1>
        <button
          onClick={handleSync}
          className="text-sm px-3 py-1.5 rounded-md border border-slate-300 text-slate-600 hover:bg-slate-50"
        >
          Sync
        </button>
      </div>

      <div className="flex items-start gap-6 mb-8">
        <Mascot
          pnlPct={pnlPct ?? 0}
          isRunning={!!portfolio?.botconfig?.is_running}
          hasDecisions={hasTradeHistory}
          marketOpen={!!marketStatus?.market_open}
        />
        <div className="flex-1 grid grid-cols-2 sm:grid-cols-5 gap-4">
        <StatCard label="Total Value" value={fmt(portfolio?.total_value)} />
        <StatCard label="Cash" value={fmt(portfolio?.current_cash)} />
        <StatCard label="P&L" value={fmt(pnl)} sub={pct(pnlPct)} />
        <StatCard label="Starting Capital" value={fmt(portfolio?.starting_capital)} />
        <StatCard
          label="Bot Capital"
          value={fmt(portfolio?.botconfig?.allocated_capital)}
          sub="allocated to bot"
        />
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 mb-8">
        <h2 className="text-sm font-medium text-slate-700 mb-4">Portfolio Value (Cash)</h2>
        <PortfolioChart data={chartData} />
      </div>

      <h2 className="text-base font-medium text-slate-800 mb-3">Positions</h2>
      {posLoading ? (
        <Spinner />
      ) : posError ? (
        <ErrorMessage message={posError} onRetry={posRefresh} />
      ) : !positions?.length ? (
        <p className="text-sm text-slate-500">No open positions.</p>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr>
                {['Symbol', 'Qty', 'Avg Entry', 'Current', 'Market Value', 'Unrealized P&L', 'Side'].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-medium text-slate-500 uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {positions.map((pos) => (
                <tr key={pos.symbol} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{pos.symbol}</td>
                  <td className="px-4 py-3 text-slate-600">{pos.qty}</td>
                  <td className="px-4 py-3 text-slate-600">{fmt(pos.avg_entry_price)}</td>
                  <td className="px-4 py-3 text-slate-600">{fmt(pos.current_price)}</td>
                  <td className="px-4 py-3 text-slate-600">{fmt(pos.market_value)}</td>
                  <td className={`px-4 py-3 font-medium ${Number(pos.unrealized_pl) >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                    {fmt(pos.unrealized_pl)}
                  </td>
                  <td className="px-4 py-3 text-slate-600 capitalize">{pos.side}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <WatchlistCharts />
    </Layout>
  )
}
