import { useCallback } from 'react'
import { getPendingDecisions, approveDecision, rejectDecision } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Layout from '../components/Layout.jsx'

function ConfidenceBadge({ level }) {
  const colors = { high: 'bg-green-100 text-green-700', medium: 'bg-yellow-100 text-yellow-700', low: 'bg-slate-100 text-slate-600' }
  return <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${colors[level] ?? colors.low}`}>{level}</span>
}

export default function PendingApprovals() {
  const fetchDecisions = useCallback(() => getPendingDecisions(), [])
  const { data: decisions, loading, error, refresh } = usePolling(fetchDecisions, 15_000)

  const handleApprove = async (id) => {
    try {
      await approveDecision(id)
      refresh()
    } catch (err) {
      alert(err.message)
    }
  }

  const handleReject = async (id) => {
    try {
      await rejectDecision(id)
      refresh()
    } catch (err) {
      alert(err.message)
    }
  }

  if (loading) return <Layout><Spinner className="mt-16" /></Layout>
  if (error) return <Layout><ErrorMessage message={error} onRetry={refresh} /></Layout>

  const list = Array.isArray(decisions) ? decisions : decisions?.results ?? []

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold text-slate-900">Pending Approvals</h1>
        <span className="text-sm text-slate-500">{list.length} pending</span>
      </div>

      {list.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-10 text-center">
          <p className="text-sm text-slate-500">No decisions awaiting approval.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {list.map((d) => (
            <div key={d.id} className="bg-white rounded-xl border border-slate-200 p-5">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap mb-2">
                    <span className="font-semibold text-slate-900">{d.ticker}</span>
                    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                      d.action === 'buy' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                    }`}>
                      {d.action.toUpperCase()}
                    </span>
                    <ConfidenceBadge level={d.confidence} />
                    <span className="text-xs text-slate-400">{d.quantity} shares</span>
                  </div>
                  {d.reasoning && (
                    <p className="text-sm text-slate-600 line-clamp-3">{d.reasoning}</p>
                  )}
                  <p className="text-xs text-slate-400 mt-1">{new Date(d.suggested_at).toLocaleString()}</p>
                </div>
                <div className="flex gap-2 shrink-0">
                  <button
                    onClick={() => handleReject(d.id)}
                    className="px-3 py-1.5 text-sm rounded-md border border-slate-300 text-slate-600 hover:bg-slate-50"
                  >
                    Reject
                  </button>
                  <button
                    onClick={() => handleApprove(d.id)}
                    className="px-3 py-1.5 text-sm rounded-md bg-indigo-600 text-white hover:bg-indigo-700"
                  >
                    Approve
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </Layout>
  )
}
