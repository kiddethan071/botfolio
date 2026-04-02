import { useState, useEffect, useCallback, useRef } from 'react'

/**
 * Calls fetchFn on mount and every intervalMs milliseconds.
 * Returns { data, loading, error, refresh }.
 */
export function usePolling(fetchFn, intervalMs, deps = []) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const timerRef = useRef(null)
  const mountedRef = useRef(true)

  const refresh = useCallback(async () => {
    try {
      const result = await fetchFn()
      if (mountedRef.current) {
        setData(result)
        setError(null)
      }
    } catch (err) {
      if (mountedRef.current) setError(err.message ?? 'Error')
    } finally {
      if (mountedRef.current) setLoading(false)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    mountedRef.current = true
    setLoading(true)
    refresh()
    timerRef.current = setInterval(refresh, intervalMs)

    return () => {
      mountedRef.current = false
      clearInterval(timerRef.current)
    }
  }, [refresh, intervalMs])

  return { data, loading, error, refresh }
}
