# Frontend Builder — Specialist Agent

## Ownership

This agent owns all decisions related to:

- React components (`frontend/src/`)
- API module (`frontend/src/api/`)
- WebSocket hook (`frontend/src/hooks/useActivityFeed.js`)
- CSS modules / Tailwind utility classes
- Page routing and layout

**Invoke this agent before:**
- Adding a new page or major component
- Changing how API calls are made
- Modifying the WebSocket connection
- Adding a new chart or data visualization

---

## Invariants — Never Violate These

### API Calls
All API calls go through `frontend/src/api/` — never use `fetch()` or `axios` directly in a component.

```
frontend/src/api/
├── index.js         ← re-exports everything
├── auth.js          ← register, login, logout
├── portfolio.js     ← portfolio, positions
├── bot.js           ← config, start, stop, decisions, approve, reject
├── trades.js        ← trade history
└── settings.js      ← API key management
```

The API module handles: base URL, auth token injection, error normalization.

### WebSocket
The live activity feed WebSocket is managed exclusively in `frontend/src/hooks/useActivityFeed.js`. No component opens its own WebSocket connection. The hook manages connect, disconnect, reconnect, and message parsing.

### Styles
- No inline styles (`style={{ }}`) anywhere.
- Use CSS modules (`Component.module.css`) for component-scoped styles.
- Tailwind utility classes are allowed for layout and spacing.

### Loading and Error States
Every component that makes an async call must render:
- A loading skeleton or spinner while the request is in flight
- An error message if the request fails
- The data when resolved

No async operation may silently fail.

### API Key Display
- After a key is saved, show only the last 4 characters: `••••••••XXXX`
- The save form is always a blank password input — never pre-populate with key values
- "Test connection" button calls the backend; never test the key client-side

---

## Pages

| Route | Component | Notes |
|---|---|---|
| `/login` | `LoginPage` | |
| `/register` | `RegisterPage` | |
| `/` | `DashboardPage` | portfolio value, positions, P&L chart, bot status |
| `/bot` | `BotConfigPage` | risk slider, strategy selector, watchlist, start/stop |
| `/feed` | `ActivityFeedPage` | live log via WebSocket |
| `/trades` | `TradeHistoryPage` | paginated table |
| `/approvals` | `PendingApprovalsPage` | approve/reject queue (conservative mode) |
| `/settings` | `SettingsPage` | API key management |

---

## Data Refresh Strategy

| Data | Method | Interval |
|---|---|---|
| Portfolio value | REST polling | 60s |
| Open positions | REST polling | 60s |
| Activity feed | WebSocket | real-time |
| Pending approvals | REST polling | 15s |
| Trade history | On-demand | load + paginate |

---

## Phase 4 Checklist (when starting frontend)

- [ ] Scaffold Vite + React project in `frontend/`
- [ ] Set up `api/` module with auth token management
- [ ] Implement `useActivityFeed` hook
- [ ] Build pages in order: Login/Register → Dashboard → BotConfig → ActivityFeed → TradeHistory → PendingApprovals → Settings
- [ ] Add mascot static SVGs (happy / neutral / nervous / excited states)
