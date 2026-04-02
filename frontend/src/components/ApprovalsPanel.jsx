import { useCallback } from 'react'
import { getPendingDecisions, approveDecision, rejectDecision } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Spinner from './Spinner.jsx'
import ErrorMessage from './ErrorMessage.jsx'

export default function ApprovalsPanel() {
  const fetchDecisions = useCallback(() => getPendingDecisions(), [])
  const { data: decisions, loading, error, refresh } = usePolling(fetchDecisions, 15_000)

  const handleApprove = async (id) => {
    try { await approveDecision(id); refresh() } catch (err) { alert(err.message) }
  }
  const handleReject = async (id) => {
    try { await rejectDecision(id); refresh() } catch (err) { alert(err.message) }
  }

  if (loading) return <Spinner className="mt-4" />
  if (error)   return <ErrorMessage message={error} onRetry={refresh} className="mt-2" />

  const list = Array.isArray(decisions) ? decisions : decisions?.results ?? []

  if (!list.length) {
    return (
      <div className="bg-dk-surface border border-dk-border rounded-xl p-6 text-center">
        <p className="text-sm text-dk-muted">No decisions awaiting approval.</p>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {list.map((d) => (
        <div key={d.id} className="bg-dk-surface border border-dk-border rounded-xl p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap mb-1.5">
                <span className="font-mono font-semibold text-dk-text">{d.ticker}</span>
                <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                  d.action === 'buy' ? 'bg-dk-gain/10 text-dk-gain' : 'bg-dk-loss/10 text-dk-loss'
                }`}>
                  {d.action.toUpperCase()}
                </span>
                <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                  d.confidence === 'high'   ? 'bg-dk-gain/10 text-dk-gain' :
                  d.confidence === 'medium' ? 'bg-amber-400/10 text-amber-400' :
                                              'bg-dk-surface2 text-dk-muted'
                }`}>
                  {d.confidence}
                </span>
                <span className="text-xs text-dk-dim font-mono">{d.quantity} shares</span>
              </div>
              {d.reasoning && (
                <p className="text-sm text-dk-muted line-clamp-3">{d.reasoning}</p>
              )}
              <p className="text-xs text-dk-dim mt-1 font-mono">
                {new Date(d.suggested_at).toLocaleString()}
              </p>
            </div>
            <div className="flex gap-2 shrink-0">
              <button
                onClick={() => handleReject(d.id)}
                className="px-3 py-1.5 text-xs rounded border border-dk-border text-dk-muted hover:text-dk-loss hover:border-dk-loss/50 transition-colors"
              >
                Reject
              </button>
              <button
                onClick={() => handleApprove(d.id)}
                className="px-3 py-1.5 text-xs rounded border border-dk-accent/50 text-dk-accent hover:bg-dk-accent/10 transition-colors"
              >
                Approve
              </button>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
