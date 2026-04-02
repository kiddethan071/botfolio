import { useState, useCallback } from 'react'
import { getPortfolio, getChartData, getMarketStatus, startBot, stopBot } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import { useActivityFeed } from '../hooks/useActivityFeed.js'
import Layout from '../components/Layout.jsx'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Mascot from '../components/Mascot.jsx'
import PortfolioChart from '../components/PortfolioChart.jsx'
import ApprovalsPanel from '../components/ApprovalsPanel.jsx'
import { Link } from 'react-router-dom'

function EventBadge({ type }) {
  const styles = {
    trade:    'bg-dk-accent/10 text-dk-accent',
    decision: 'bg-amber-400/10 text-amber-400',
    error:    'bg-dk-loss/10 text-dk-loss',
    info:     'bg-dk-surface2 text-dk-muted',
  }
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${styles[type] ?? styles.info}`}>
      {type}
    </span>
  )
}

export default function MyBot() {
  const fetchPortfolio    = useCallback(() => getPortfolio(), [])
  const fetchChart        = useCallback(() => getChartData(), [])
  const fetchMarketStatus = useCallback(() => getMarketStatus(), [])

  const { data: portfolio, loading, error, refresh } = usePolling(fetchPortfolio, 60_000)
  const { data: chartData }     = usePolling(fetchChart, 60_000)
  const { data: marketStatus }  = usePolling(fetchMarketStatus, 60_000)

  const { events, connected, clearEvents } = useActivityFeed(portfolio?.id)

  const [toggling, setToggling] = useState(false)

  if (loading) return <Layout><Spinner className="mt-16" /></Layout>
  if (error)   return <Layout><ErrorMessage message={error} onRetry={refresh} /></Layout>

  const isRunning  = !!portfolio?.botconfig?.is_running
  const marketOpen = !!marketStatus?.market_open
  const hasDecisions = chartData && chartData.length > 1

  const pnl = portfolio && hasDecisions
    ? Number(portfolio.total_value) - Number(portfolio.starting_capital)
    : 0
  const pnlPct = portfolio && hasDecisions && Number(portfolio.starting_capital) > 0
    ? (pnl / Number(portfolio.starting_capital)) * 100
    : 0

  const handleToggle = async () => {
    setToggling(true)
    try {
      isRunning ? await stopBot() : await startBot()
      refresh()
    } catch (err) {
      alert(err.message)
    } finally {
      setToggling(false)
    }
  }

  const strategyLabel = portfolio?.botconfig?.strategy?.replace(/_/g, ' ') ?? '—'
  const riskLabel = portfolio?.botconfig?.risk_level ?? '—'

  return (
    <Layout>
      {/* Top section — mascot + bot status */}
      <div className="flex items-start gap-6 mb-8">
        <div className="w-28 h-28 flex-shrink-0">
          <Mascot pnlPct={pnlPct} isRunning={isRunning} hasDecisions={hasDecisions} marketOpen={marketOpen} />
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <h1 className="text-2xl font-bold text-dk-text leading-tight">
                {portfolio?.name ?? 'My Bot'}
              </h1>
              <p className="text-xs text-dk-dim font-mono mt-0.5">Real Time · Paper Trading</p>

              <div className="flex items-center gap-4 mt-3">
                <div className="flex items-center gap-1.5">
                  <span className={`h-2 w-2 rounded-full ${isRunning ? 'bg-dk-gain' : 'bg-dk-muted'}`} />
                  <span className="text-sm text-dk-muted">
                    {isRunning ? 'Running' : 'Stopped'}
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className={`h-1.5 w-1.5 rounded-full ${connected ? 'bg-dk-gain' : 'bg-dk-muted'}`} />
                  <span className="text-xs text-dk-dim">{connected ? 'Feed live' : 'Connecting…'}</span>
                </div>
              </div>

              <div className="flex items-center gap-3 mt-2 text-xs text-dk-dim font-mono">
                <span>strategy: <span className="text-dk-muted">{strategyLabel}</span></span>
                <span>risk: <span className="text-dk-muted">{riskLabel}</span></span>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <Link
                to="/bot"
                className="px-3 py-1.5 text-sm rounded border border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted transition-colors"
              >
                Configure
              </Link>
              <button
                onClick={handleToggle}
                disabled={toggling}
                className={`px-4 py-1.5 text-sm font-medium rounded border transition-colors disabled:opacity-50 ${
                  isRunning
                    ? 'border-dk-loss/50 text-dk-loss hover:bg-dk-loss/10'
                    : 'border-dk-gain/50 text-dk-gain hover:bg-dk-gain/10'
                }`}
              >
                {toggling ? '…' : isRunning ? 'Stop Bot' : 'Start Bot'}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Middle section — chart + approvals side by side */}
      <div className="flex gap-4 items-start mb-8">
        <div className="bg-dk-surface border border-dk-border rounded-xl p-5 flex-1 min-w-0">
          <h2 className="text-xs font-medium text-dk-muted uppercase tracking-wider mb-4">
            Portfolio Performance
          </h2>
          <PortfolioChart data={chartData} />
        </div>

        <div className="w-64 flex-shrink-0">
          <h2 className="text-xs font-medium text-dk-muted uppercase tracking-wider mb-3 px-0.5">
            Pending Approvals
          </h2>
          <ApprovalsPanel />
        </div>
      </div>

      {/* Bottom section — activity feed */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-base font-medium text-dk-text">Activity Feed</h2>
          <button
            onClick={clearEvents}
            className="text-xs text-dk-dim hover:text-dk-muted transition-colors"
          >
            Clear
          </button>
        </div>

        {events.length === 0 ? (
          <div className="bg-dk-surface border border-dk-border rounded-xl p-8 text-center">
            {connected ? (
              <>
                <p className="text-sm text-dk-muted">Connected — waiting for bot activity.</p>
                <p className="text-xs text-dk-dim mt-1">Events will appear here in real time.</p>
              </>
            ) : (
              <p className="text-sm text-dk-muted">Connecting to activity feed…</p>
            )}
          </div>
        ) : (
          <div className="space-y-1.5">
            {events.map((evt, i) => (
              <div
                key={i}
                className="bg-dk-surface border border-dk-border rounded-lg px-4 py-3 flex items-start gap-3"
              >
                <EventBadge type={evt.type} />
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-dk-text break-words">{evt.message ?? JSON.stringify(evt)}</p>
                  {evt.timestamp && (
                    <p className="text-xs text-dk-dim mt-0.5 font-mono">
                      {new Date(evt.timestamp).toLocaleString()}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Layout>
  )
}
