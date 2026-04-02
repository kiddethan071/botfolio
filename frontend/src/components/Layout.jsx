import { useCallback } from 'react'
import { NavLink, Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import { getActiveBacktest } from '../api/index.js'
import { usePolling } from '../hooks/usePolling.js'

const navItems = [
  { to: '/',          label: 'My Bot',     end: true },
  { to: '/portfolio', label: 'Portfolio'             },
  { to: '/markets',   label: 'Markets'               },
  { to: '/replay',    label: 'Bot Replay'            },
  { to: '/settings',  label: 'Settings'              },
]

export default function Layout({ children }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const fetchActiveBacktest = useCallback(() => getActiveBacktest(), [])
  const { data: activeBacktest } = usePolling(fetchActiveBacktest, 30_000)

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen bg-dk-bg">
      <nav className="bg-dk-surface border-b border-dk-border">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-14 items-center justify-between">
            <div className="flex items-center gap-8">
              <span className="text-base font-bold text-dk-accent tracking-wide">BotFolio</span>
              <div className="hidden sm:flex gap-0.5">
                {navItems.map(({ to, label, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    className={({ isActive }) =>
                      `px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                        isActive
                          ? 'text-dk-accent bg-dk-accent/10'
                          : 'text-dk-muted hover:text-dk-text hover:bg-dk-surface2'
                      }`
                    }
                  >
                    {label}
                  </NavLink>
                ))}
              </div>
            </div>
            <div className="flex items-center gap-4">
              <span className="text-xs text-dk-dim font-mono">{user?.username}</span>
              <button
                onClick={handleLogout}
                className="text-xs font-medium text-dk-muted hover:text-dk-text transition-colors"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      </nav>

      {activeBacktest?.status === 'running' && (
        <div className="bg-amber-400/10 border-b border-amber-400/20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-2 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-400 animate-pulse" />
              <span className="text-sm text-amber-400 font-medium">Bot Replay running</span>
              <span className="text-xs text-amber-400/70 font-mono">
                · simulating {activeBacktest.simulated_date}
              </span>
            </div>
            <Link to="/replay" className="text-xs text-amber-400 hover:text-amber-300 transition-colors">
              View →
            </Link>
          </div>
        </div>
      )}

      <main className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-8">
        {children}
      </main>
    </div>
  )
}
