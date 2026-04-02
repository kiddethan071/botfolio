import { useState, useCallback } from 'react'
import { getTrades } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'
import Spinner from '../components/Spinner.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Layout from '../components/Layout.jsx'

function fmt(n) {
  return n == null ? '—' : `$${Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export default function TradeHistory() {
  const [page, setPage] = useState(1)

  const fetchTrades = useCallback(() => getTrades(page), [page])
  const { data, loading, error, refresh } = usePolling(fetchTrades, 60_000)

  if (loading) return <Layout><Spinner className="mt-16" /></Layout>
  if (error) return <Layout><ErrorMessage message={error} onRetry={refresh} /></Layout>

  const list = data?.results ?? []
  const count = data?.count ?? 0
  const hasNext = !!data?.next
  const hasPrev = !!data?.previous
  const totalPages = Math.ceil(count / 20)

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold text-slate-900">Trade History</h1>
        <span className="text-sm text-slate-500">{count} total trades</span>
      </div>

      {list.length === 0 ? (
        <p className="text-sm text-slate-500">No trades yet.</p>
      ) : (
        <>
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden mb-4">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  {['Time', 'Ticker', 'Action', 'Qty', 'Price', 'Total', 'Auto'].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-medium text-slate-500 uppercase tracking-wide">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {list.map((t) => (
                  <tr key={t.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                      {new Date(t.executed_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">{t.ticker}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                        t.action === 'buy' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                      }`}>
                        {t.action.toUpperCase()}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{t.quantity}</td>
                    <td className="px-4 py-3 text-slate-600">{fmt(t.price_at_execution)}</td>
                    <td className="px-4 py-3 text-slate-600">{fmt(t.quantity * t.price_at_execution)}</td>
                    <td className="px-4 py-3 text-slate-500">{t.was_auto_approved ? 'Yes' : 'No'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination controls */}
          <div className="flex items-center justify-between text-sm text-slate-500">
            <span>Page {page} of {totalPages}</span>
            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => p - 1)}
                disabled={!hasPrev}
                className="px-3 py-1.5 rounded-md border border-slate-300 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <button
                onClick={() => setPage((p) => p + 1)}
                disabled={!hasNext}
                className="px-3 py-1.5 rounded-md border border-slate-300 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </Layout>
  )
}
