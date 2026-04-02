/**
 * Single custom hook for the WebSocket activity feed.
 * Manages connection, reconnect with backoff, and message parsing.
 * Only this hook may open a WebSocket connection.
 */
import { useState, useEffect, useRef, useCallback } from 'react'
import { getTokens } from '../api/client.js'

const MAX_RECONNECT_DELAY_MS = 30_000
const INITIAL_RECONNECT_DELAY_MS = 1_000

export function useActivityFeed(portfolioId) {
  const [events, setEvents] = useState([])
  const [connected, setConnected] = useState(false)
  const [error, setError] = useState(null)

  const wsRef = useRef(null)
  const reconnectDelay = useRef(INITIAL_RECONNECT_DELAY_MS)
  const reconnectTimer = useRef(null)
  const unmounted = useRef(false)

  const connect = useCallback(() => {
    if (!portfolioId || unmounted.current) return

    const { access } = getTokens()
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const host = window.location.host
    const url = `${protocol}://${host}/ws/portfolio/${portfolioId}/?token=${access ?? ''}`

    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      if (unmounted.current) return
      setConnected(true)
      setError(null)
      reconnectDelay.current = INITIAL_RECONNECT_DELAY_MS
    }

    ws.onmessage = (evt) => {
      if (unmounted.current) return
      try {
        const msg = JSON.parse(evt.data)
        setEvents((prev) => [msg, ...prev].slice(0, 200))
      } catch {
        // ignore malformed frames
      }
    }

    ws.onerror = () => {
      if (unmounted.current) return
      setError('WebSocket error')
    }

    ws.onclose = () => {
      if (unmounted.current) return
      setConnected(false)
      reconnectTimer.current = setTimeout(() => {
        if (!unmounted.current) {
          reconnectDelay.current = Math.min(
            reconnectDelay.current * 2,
            MAX_RECONNECT_DELAY_MS
          )
          connect()
        }
      }, reconnectDelay.current)
    }
  }, [portfolioId])

  useEffect(() => {
    unmounted.current = false
    connect()

    return () => {
      unmounted.current = true
      clearTimeout(reconnectTimer.current)
      if (wsRef.current) {
        wsRef.current.onclose = null
        wsRef.current.close()
      }
    }
  }, [connect])

  const clearEvents = useCallback(() => setEvents([]), [])

  return { events, connected, error, clearEvents }
}
