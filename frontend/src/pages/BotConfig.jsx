import { useState, useCallback, useEffect, useRef } from 'react'
import { getBotConfig, updateBotConfig, startBot, stopBot } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Layout from '../components/Layout.jsx'

const RISK_LEVELS  = ['conservative', 'moderate', 'aggressive']
const STRATEGIES   = ['momentum', 'moving_average', 'rsi']
const POPULAR_TICKERS = ['AAPL', 'TSLA', 'NVDA', 'MSFT', 'AMZN', 'GOOGL', 'META', 'AMD', 'SPY', 'QQQ']

const RISK_INFO = {
  conservative: {
    title: 'Conservative Mode',
    accent: 'text-dk-accent',
    headerBg: 'bg-dk-accent/10 border-dk-accent/20',
    bullets: [
      'Bot suggests trades but waits for your approval before executing anything.',
      'Maximum 5% of allocated capital per position.',
      'Stop loss triggers at 3% loss.',
      'Best for users who want to stay in control of every decision.',
    ],
  },
  moderate: {
    title: 'Moderate Mode',
    accent: 'text-amber-400',
    headerBg: 'bg-amber-400/10 border-amber-400/20',
    bullets: [
      'Bot auto-executes medium and high confidence signals without approval.',
      'Low confidence signals still require your approval.',
      'Maximum 10% of allocated capital per position.',
      'Stop loss triggers at 5% loss.',
      'Balanced between automation and oversight.',
    ],
  },
  aggressive: {
    title: 'Aggressive Mode',
    accent: 'text-dk-loss',
    headerBg: 'bg-dk-loss/10 border-dk-loss/20',
    bullets: [
      'Bot executes all signals automatically without any approval.',
      'Maximum 20% of allocated capital per position.',
      'Stop loss triggers at 8% loss.',
      'Fully autonomous — best for users comfortable with automated trading.',
    ],
  },
}

const STRATEGY_INFO = {
  momentum: {
    title: 'Momentum',
    what: 'Buys stocks showing strong upward price movement and sells when momentum reverses.',
    best: 'Trending markets with clear directional moves.',
    risk: 'Whipsaws in choppy, sideways markets can trigger repeated false signals.',
  },
  moving_average: {
    title: 'Moving Average Crossover',
    what: 'Uses two moving averages of different time periods. Buys when the faster average crosses above the slower one, sells on the reverse.',
    best: 'Sustained trending markets where price moves steadily in one direction.',
    risk: 'Lagging indicator — signals arrive after the move has already started, reducing potential gains.',
  },
  rsi: {
    title: 'RSI (Relative Strength Index)',
    what: 'Identifies overbought and oversold conditions. Buys when RSI drops below 30 (oversold), sells when it rises above 70 (overbought).',
    best: 'Range-bound markets where price oscillates between support and resistance.',
    risk: 'RSI can stay at extreme levels for extended periods during strong trends, causing premature entries or exits.',
  },
}

const inputCls  = 'w-full rounded-md border border-dk-border bg-dk-surface2 text-dk-text px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-dk-accent'
const labelCls  = 'block text-sm font-medium text-dk-muted mb-1'

function RiskExplainer({ riskLevel }) {
  const info = RISK_INFO[riskLevel]
  if (!info) return null
  return (
    <div className="bg-dk-surface rounded-xl border border-dk-border overflow-hidden">
      <div className={`px-4 py-3 border-b ${info.headerBg}`}>
        <p className={`text-sm font-semibold ${info.accent}`}>{info.title}</p>
      </div>
      <ul className="px-4 py-3 space-y-2">
        {info.bullets.map((b, i) => (
          <li key={i} className="flex items-start gap-2 text-sm text-dk-muted">
            <span className={`mt-1.5 h-1.5 w-1.5 rounded-full flex-shrink-0 ${info.accent.replace('text-', 'bg-')}`} />
            {b}
          </li>
        ))}
      </ul>
    </div>
  )
}

function StrategyExplainer({ strategy }) {
  const info = STRATEGY_INFO[strategy]
  if (!info) return null
  return (
    <div className="bg-dk-surface rounded-xl border border-dk-border overflow-hidden">
      <div className="px-4 py-3 border-b bg-dk-accent/10 border-dk-accent/20">
        <p className="text-sm font-semibold text-dk-accent">{info.title}</p>
      </div>
      <div className="px-4 py-3 space-y-3 text-sm text-dk-muted">
        <p>{info.what}</p>
        <div>
          <span className="font-medium text-dk-text">Best in: </span>
          {info.best}
        </div>
        <div>
          <span className="font-medium text-dk-text">Main risk: </span>
          {info.risk}
        </div>
      </div>
    </div>
  )
}

export default function BotConfig() {
  const fetchConfig = useCallback(() => getBotConfig(), [])
  const { data: config, loading, error, refresh } = usePolling(fetchConfig, 60_000)

  const [form, setForm]         = useState(null)
  const [saving, setSaving]     = useState(false)
  const [saveError, setSaveError]   = useState(null)
  const [saveSuccess, setSaveSuccess] = useState(false)
  const toastTimer = useRef(null)
  const [toggling, setToggling] = useState(false)

  useEffect(() => {
    if (config && !form) {
      setForm({
        risk_level:          config.risk_level,
        strategy:            config.strategy,
        watchlist:           config.watchlist.join(', '),
        max_position_size_pct: config.max_position_size_pct,
        stop_loss_pct:       config.stop_loss_pct,
        allocated_capital:   config.allocated_capital ?? '',
      })
    }
  }, [config, form])

  if (loading) return <Layout><Spinner className="mt-16" /></Layout>
  if (error)   return <Layout><ErrorMessage message={error} onRetry={refresh} /></Layout>

  const set = (field) => (e) => setForm((prev) => ({ ...prev, [field]: e.target.value }))

  const addTicker = (ticker) => {
    setForm((prev) => {
      const current = prev.watchlist.split(',').map((t) => t.trim().toUpperCase()).filter(Boolean)
      if (current.includes(ticker)) return prev
      return { ...prev, watchlist: [...current, ticker].join(', ') }
    })
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    setSaveError(null)
    setSaveSuccess(false)
    try {
      const watchlist = form.watchlist.split(',').map((t) => t.trim().toUpperCase()).filter(Boolean)
      await updateBotConfig({
        risk_level: form.risk_level,
        strategy: form.strategy,
        watchlist,
        max_position_size_pct: form.max_position_size_pct,
        stop_loss_pct: form.stop_loss_pct,
        allocated_capital: form.allocated_capital || null,
      })
      refresh()
      setSaveSuccess(true)
      clearTimeout(toastTimer.current)
      toastTimer.current = setTimeout(() => setSaveSuccess(false), 3000)
    } catch (err) {
      setSaveError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const handleToggle = async () => {
    setToggling(true)
    try {
      config.is_running ? await stopBot() : await startBot()
      refresh()
    } catch (err) {
      alert(err.message)
    } finally {
      setToggling(false)
    }
  }

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold text-dk-text">Bot Configuration</h1>
        <button
          onClick={handleToggle}
          disabled={toggling}
          className={`px-4 py-1.5 text-sm font-medium rounded border transition-colors disabled:opacity-50 ${
            config.is_running
              ? 'border-dk-loss/50 text-dk-loss hover:bg-dk-loss/10'
              : 'border-dk-gain/50 text-dk-gain hover:bg-dk-gain/10'
          }`}
        >
          {toggling ? '…' : config.is_running ? 'Stop Bot' : 'Start Bot'}
        </button>
      </div>

      <div className="mb-5 flex items-center gap-2">
        <span className={`h-2 w-2 rounded-full ${config.is_running ? 'bg-dk-gain' : 'bg-dk-muted'}`} />
        <span className="text-sm text-dk-muted">{config.is_running ? 'Running' : 'Stopped'}</span>
      </div>

      {form && (
        <div className="flex flex-col lg:flex-row gap-6 items-start">
          {/* Config form */}
          <form onSubmit={handleSave} className="bg-dk-surface rounded-xl border border-dk-border p-6 space-y-5 w-full lg:max-w-lg lg:flex-shrink-0">
            {saveSuccess && (
              <div className="rounded-md bg-dk-gain/10 border border-dk-gain/30 p-3 text-sm text-dk-gain">
                Changes saved successfully.
              </div>
            )}
            {saveError && <ErrorMessage message={saveError} />}

            <div>
              <label className={labelCls}>Risk Level</label>
              <select value={form.risk_level} onChange={set('risk_level')} className={inputCls}>
                {RISK_LEVELS.map((r) => <option key={r} value={r}>{r.charAt(0).toUpperCase() + r.slice(1)}</option>)}
              </select>
            </div>

            <div>
              <label className={labelCls}>Strategy</label>
              <select value={form.strategy} onChange={set('strategy')} className={inputCls}>
                {STRATEGIES.map((s) => <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>)}
              </select>
            </div>

            <div>
              <label className={labelCls}>
                Watchlist <span className="font-normal text-dk-dim">(comma-separated tickers)</span>
              </label>
              <input
                type="text"
                value={form.watchlist}
                onChange={set('watchlist')}
                placeholder="AAPL, TSLA, MSFT"
                className={inputCls}
              />
              <div className="mt-2">
                <p className="text-xs text-dk-dim mb-1.5">Quick add</p>
                <div className="flex flex-wrap gap-1.5">
                  {POPULAR_TICKERS.map((ticker) => {
                    const inList = form.watchlist.split(',').map((t) => t.trim().toUpperCase()).filter(Boolean).includes(ticker)
                    return (
                      <button
                        key={ticker}
                        type="button"
                        onClick={() => addTicker(ticker)}
                        className={`px-2 py-0.5 rounded text-xs font-mono font-medium border transition-colors ${
                          inList
                            ? 'bg-dk-accent/10 text-dk-accent border-dk-accent/30 cursor-default'
                            : 'bg-dk-surface2 text-dk-muted border-dk-border hover:text-dk-accent hover:border-dk-accent/30'
                        }`}
                      >
                        {ticker}{inList ? ' ✓' : ''}
                      </button>
                    )
                  })}
                </div>
              </div>
            </div>

            <div>
              <label className={labelCls}>
                Allocated Capital <span className="font-normal text-dk-dim">(USD the bot may use)</span>
              </label>
              <input
                type="number"
                step="1"
                min="1"
                value={form.allocated_capital}
                onChange={set('allocated_capital')}
                placeholder="e.g. 10000"
                className={inputCls}
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={labelCls}>Max Position Size %</label>
                <input type="number" step="0.1" min="1" max="100" value={form.max_position_size_pct} onChange={set('max_position_size_pct')} className={inputCls} />
              </div>
              <div>
                <label className={labelCls}>Stop Loss %</label>
                <input type="number" step="0.1" min="0.1" max="50" value={form.stop_loss_pct} onChange={set('stop_loss_pct')} className={inputCls} />
              </div>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="rounded-md border border-dk-accent/60 text-dk-accent px-4 py-2 text-sm font-medium hover:bg-dk-accent/10 disabled:opacity-50 transition-colors"
            >
              {saving ? 'Saving…' : 'Save changes'}
            </button>
          </form>

          {/* Live explainer panels */}
          <div className="w-full lg:min-w-[280px] lg:max-w-sm space-y-4">
            <RiskExplainer riskLevel={form.risk_level} />
            <StrategyExplainer strategy={form.strategy} />
          </div>
        </div>
      )}
    </Layout>
  )
}
