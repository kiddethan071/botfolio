import { useState } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { login } from '../api/index.js'
import { useAuth } from '../context/AuthContext.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'

export default function Login() {
  const [username, setUsername]   = useState('')
  const [password, setPassword]   = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError]         = useState(null)

  const { reload }   = useAuth()
  const navigate     = useNavigate()
  const location     = useLocation()
  const from         = location.state?.from?.pathname || '/'

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await login(username, password)
      await reload()
      navigate(from, { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const inputCls = 'w-full rounded-md border border-dk-border bg-dk-surface2 text-dk-text px-3 py-2 text-sm placeholder-dk-dim focus:outline-none focus:ring-2 focus:ring-dk-accent'

  return (
    <div className="min-h-screen bg-dk-bg flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <h1 className="text-2xl font-bold text-dk-accent mb-1 text-center tracking-wide">BotFolio</h1>
        <p className="text-sm text-dk-muted text-center mb-8">Sign in to your account</p>

        <form onSubmit={handleSubmit} className="bg-dk-surface rounded-xl border border-dk-border p-6 space-y-4">
          {error && <ErrorMessage message={error} />}

          <div>
            <label className="block text-sm font-medium text-dk-muted mb-1">Username</label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoFocus
              className={inputCls}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-dk-muted mb-1">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className={inputCls}
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md border border-dk-accent/60 text-dk-accent px-4 py-2 text-sm font-medium hover:bg-dk-accent/10 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>

        <p className="text-sm text-center text-dk-dim mt-4">
          Don't have an account?{' '}
          <Link to="/register" className="text-dk-accent hover:underline">
            Register
          </Link>
        </p>
      </div>
    </div>
  )
}
