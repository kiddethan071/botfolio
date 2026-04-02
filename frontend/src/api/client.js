/**
 * Base HTTP client with JWT auth and transparent token refresh.
 * All API calls go through request() — never use fetch() directly in components.
 */

const BASE = '/api'

function getTokens() {
  return {
    access: localStorage.getItem('access_token'),
    refresh: localStorage.getItem('refresh_token'),
  }
}

function setTokens({ access, refresh }) {
  if (access) localStorage.setItem('access_token', access)
  if (refresh) localStorage.setItem('refresh_token', refresh)
}

function clearTokens() {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
}

async function refreshAccessToken() {
  const { refresh } = getTokens()
  if (!refresh) throw new Error('No refresh token')

  const res = await fetch(`${BASE}/auth/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  })

  if (!res.ok) {
    clearTokens()
    throw new Error('Session expired')
  }

  const data = await res.json()
  setTokens({ access: data.access })
  return data.access
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.status = status
    this.data = data
  }
}

async function request(path, options = {}, retry = true) {
  const { access } = getTokens()
  const headers = {
    'Content-Type': 'application/json',
    ...(access ? { Authorization: `Bearer ${access}` } : {}),
    ...options.headers,
  }

  const res = await fetch(`${BASE}${path}`, { ...options, headers })

  if (res.status === 401 && retry) {
    try {
      const newAccess = await refreshAccessToken()
      return request(path, {
        ...options,
        headers: { ...options.headers, Authorization: `Bearer ${newAccess}` },
      }, false)
    } catch {
      clearTokens()
      window.dispatchEvent(new Event('auth:logout'))
      throw new ApiError('Session expired', 401, null)
    }
  }

  if (!res.ok) {
    let data = null
    try { data = await res.json() } catch {}
    const message = data?.detail || data?.non_field_errors?.[0] || `HTTP ${res.status}`
    throw new ApiError(message, res.status, data)
  }

  if (res.status === 204) return null
  return res.json()
}

export { request, setTokens, clearTokens, getTokens }
