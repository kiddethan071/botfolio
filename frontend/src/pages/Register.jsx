import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { register } from '../api/index.js'
import ErrorMessage from '../components/ErrorMessage.jsx'

export default function Register() {
  const [form, setForm]           = useState({ username: '', email: '', password: '', password2: '' })
  const [submitting, setSubmitting] = useState(false)
  const [error, setError]         = useState(null)
  const navigate                  = useNavigate()

  const set = (field) => (e) => setForm((prev) => ({ ...prev, [field]: e.target.value }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (form.password !== form.password2) {
      setError('Passwords do not match')
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      await register(form.username, form.email, form.password, form.password2)
      navigate('/login')
    } catch (err) {
      const detail = err.data
        ? Object.values(err.data).flat().join(' ')
        : err.message
      setError(detail)
    } finally {
      setSubmitting(false)
    }
  }

  const inputCls = 'w-full rounded-md border border-dk-border bg-dk-surface2 text-dk-text px-3 py-2 text-sm placeholder-dk-dim focus:outline-none focus:ring-2 focus:ring-dk-accent'

  return (
    <div className="min-h-screen bg-dk-bg flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <h1 className="text-2xl font-bold text-dk-accent mb-1 text-center tracking-wide">BotFolio</h1>
        <p className="text-sm text-dk-muted text-center mb-8">Create your account</p>

        <form onSubmit={handleSubmit} className="bg-dk-surface rounded-xl border border-dk-border p-6 space-y-4">
          {error && <ErrorMessage message={error} />}

          {[
            { label: 'Username',         field: 'username',  type: 'text'     },
            { label: 'Email',            field: 'email',     type: 'email'    },
            { label: 'Password',         field: 'password',  type: 'password' },
            { label: 'Confirm password', field: 'password2', type: 'password' },
          ].map(({ label, field, type }) => (
            <div key={field}>
              <label className="block text-sm font-medium text-dk-muted mb-1">{label}</label>
              <input
                type={type}
                value={form[field]}
                onChange={set(field)}
                required
                className={inputCls}
              />
            </div>
          ))}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md border border-dk-accent/60 text-dk-accent px-4 py-2 text-sm font-medium hover:bg-dk-accent/10 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {submitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>

        <p className="text-sm text-center text-dk-dim mt-4">
          Already have an account?{' '}
          <Link to="/login" className="text-dk-accent hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}
