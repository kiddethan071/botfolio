import { useCallback } from 'react'
import { useAuth } from '../context/AuthContext.jsx'
import { useActivityFeed } from '../hooks/useActivityFeed.js'
import { usePolling } from '../hooks/usePolling.js'
import { getPortfolio } from '../api/index.js'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Layout from '../components/Layout.jsx'

function EventBadge({ type }) {
  const colors = {
    trade: 'bg-blue-100 text-blue-700',
    decision: 'bg-yellow-100 text-yellow-700',
    error: 'bg-red-100 text-red-700',
    info: 'bg-slate-100 text-slate-600',
  }
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${colors[type] ?? colors.info}`}>
      {type}
    </span>
  )
}

export default function ActivityFeed() {
  const fetchPortfolio = useCallback(() => getPortfolio(), [])
  const { data: portfolio, loading: pLoading, error: pError } = usePolling(fetchPortfolio, 60_000)

  const { events, connected, error: wsError, clearEvents } = useActivityFeed(portfolio?.id)

  if (pLoading) return <Layout><Spinner className="mt-16" /></Layout>
  if (pError) return <Layout><ErrorMessage message={pError} /></Layout>

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-semibold text-slate-900">Activity Feed</h1>
          <span className={`flex items-center gap-1.5 text-xs ${connected ? 'text-green-600' : 'text-slate-400'}`}>
            <span className={`h-1.5 w-1.5 rounded-full ${connected ? 'bg-green-500' : 'bg-slate-300'}`} />
            {connected ? 'Live' : 'Connecting…'}
          </span>
        </div>
        <button
          onClick={clearEvents}
          className="text-sm px-3 py-1.5 rounded-md border border-slate-300 text-slate-600 hover:bg-slate-50"
        >
          Clear
        </button>
      </div>

      {wsError && <ErrorMessage message={wsError} className="mb-4" />}

      {events.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-10 text-center">
          {connected ? (
            <>
              <p className="text-sm text-slate-500">Connected — waiting for bot activity.</p>
              <p className="text-xs text-slate-400 mt-1">Events will appear here in real time.</p>
            </>
          ) : (
            <p className="text-sm text-slate-500">No events yet. Activity will appear here in real time.</p>
          )}
        </div>
      ) : (
        <div className="space-y-2">
          {events.map((evt, i) => (
            <div key={i} className="bg-white rounded-lg border border-slate-200 px-4 py-3 flex items-start gap-3">
              <EventBadge type={evt.type} />
              <div className="flex-1 min-w-0">
                <p className="text-sm text-slate-800 break-words">{evt.message ?? JSON.stringify(evt)}</p>
                {evt.timestamp && (
                  <p className="text-xs text-slate-400 mt-0.5">{new Date(evt.timestamp).toLocaleString()}</p>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </Layout>
  )
}
