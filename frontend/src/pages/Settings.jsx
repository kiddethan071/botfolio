import { useState, useEffect } from 'react'
import { updateApiKeys, getBotConfig, updateBotConfig } from '../api/index.js'
import { useAuth } from '../context/AuthContext.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Layout from '../components/Layout.jsx'

const inputCls = 'w-full rounded-md border border-dk-border bg-dk-surface2 text-dk-text px-3 py-2 text-sm placeholder-dk-dim focus:outline-none focus:ring-2 focus:ring-dk-accent'

function KeyField({ label, field, value, onChange, hint }) {
  return (
    <div>
      <label className="block text-sm font-medium text-dk-muted mb-1">{label}</label>
      {hint && <p className="text-xs text-dk-dim mb-1">{hint}</p>}
      <input
        type="password"
        placeholder="Leave blank to keep current"
        value={value}
        onChange={(e) => onChange(field, e.target.value)}
        autoComplete="new-password"
        className={inputCls}
      />
    </div>
  )
}

export default function Settings() {
  const { user, reload } = useAuth()
  const [keys, setKeys]  = useState({ alpaca_api_key: '', alpaca_secret_key: '', claude_api_key: '' })
  const [saving, setSaving]   = useState(false)
  const [error, setError]     = useState(null)
  const [success, setSuccess] = useState(false)

  const [replayMode, setReplayMode] = useState(false)

  useEffect(() => {
    getBotConfig().then((cfg) => setReplayMode(cfg.replay_mode_enabled ?? false)).catch(() => {})
  }, [])

  const handleReplayModeChange = async (val) => {
    setReplayMode(val)
    try {
      await updateBotConfig({ replay_mode_enabled: val })
    } catch {
      setReplayMode(!val) // revert on failure
    }
  }

  const setField = (field, val) => setKeys((prev) => ({ ...prev, [field]: val }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    const payload = Object.fromEntries(Object.entries(keys).filter(([, v]) => v.trim()))
    if (!Object.keys(payload).length) return
    setSaving(true)
    setError(null)
    setSuccess(false)
    try {
      await updateApiKeys(payload)
      setKeys({ alpaca_api_key: '', alpaca_secret_key: '', claude_api_key: '' })
      setSuccess(true)
      reload()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Layout>
      <h1 className="text-xl font-semibold text-dk-text mb-6">Settings</h1>

      <div className="max-w-lg space-y-6">
        {/* Account info */}
        <div className="bg-dk-surface rounded-xl border border-dk-border p-6">
          <h2 className="text-xs font-semibold text-dk-muted uppercase tracking-wider mb-4">Account</h2>
          <div className="space-y-2 text-sm">
            <p className="flex items-center gap-2">
              <span className="text-dk-dim w-28">Username</span>
              <span className="font-mono text-dk-text">{user?.username}</span>
            </p>
            {user?.email && (
              <p className="flex items-center gap-2">
                <span className="text-dk-dim w-28">Email</span>
                <span className="font-mono text-dk-text">{user.email}</span>
              </p>
            )}
            <p className="flex items-center gap-2">
              <span className="text-dk-dim w-28">Alpaca keys</span>
              {user?.alpaca_key_is_set
                ? <span className="font-mono text-dk-gain">Set (…{user.alpaca_api_key_last4})</span>
                : <span className="font-mono text-dk-dim">Not set</span>}
            </p>
          </div>
        </div>

        {/* Trading mode */}
        <div className="bg-dk-surface rounded-xl border border-dk-border p-6">
          <h2 className="text-xs font-semibold text-dk-muted uppercase tracking-wider mb-4">Trading Mode</h2>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => handleReplayModeChange(false)}
              className={`px-4 py-2 rounded-md text-sm font-medium border transition-colors ${
                !replayMode
                  ? 'border-dk-accent text-dk-accent bg-dk-accent/10'
                  : 'border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted'
              }`}
            >
              Live Paper Trading
            </button>
            <button
              type="button"
              onClick={() => handleReplayModeChange(true)}
              className={`px-4 py-2 rounded-md text-sm font-medium border transition-colors ${
                replayMode
                  ? 'border-dk-accent text-dk-accent bg-dk-accent/10'
                  : 'border-dk-border text-dk-muted hover:text-dk-text hover:border-dk-muted'
              }`}
            >
              Bot Replay
            </button>
          </div>
          {replayMode && (
            <p className="mt-3 text-xs text-dk-dim">
              Configure and start a simulation from the Bot Replay page.
            </p>
          )}
        </div>

        {/* API keys form */}
        <form onSubmit={handleSubmit} className="bg-dk-surface rounded-xl border border-dk-border p-6 space-y-4">
          <h2 className="text-xs font-semibold text-dk-muted uppercase tracking-wider">API Keys</h2>

          {error && <ErrorMessage message={error} />}
          {success && (
            <div className="rounded-md bg-dk-gain/10 border border-dk-gain/30 p-3 text-sm text-dk-gain">
              Keys updated successfully.
            </div>
          )}

          <KeyField
            label="Alpaca API Key"
            field="alpaca_api_key"
            value={keys.alpaca_api_key}
            onChange={setField}
            hint="Paper trading key from alpaca.markets"
          />
          <KeyField
            label="Alpaca Secret Key"
            field="alpaca_secret_key"
            value={keys.alpaca_secret_key}
            onChange={setField}
          />
          <KeyField
            label="Claude API Key"
            field="claude_api_key"
            value={keys.claude_api_key}
            onChange={setField}
            hint="Required for bot trading — get one at console.anthropic.com"
          />

          <button
            type="submit"
            disabled={saving}
            className="rounded-md border border-dk-accent/60 text-dk-accent px-4 py-2 text-sm font-medium hover:bg-dk-accent/10 disabled:opacity-50 transition-colors"
          >
            {saving ? 'Saving…' : 'Save keys'}
          </button>
        </form>
      </div>
    </Layout>
  )
}
