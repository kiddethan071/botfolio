import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext.jsx'
import ProtectedRoute from './components/ProtectedRoute.jsx'

import Login from './pages/Login.jsx'
import Register from './pages/Register.jsx'
import MyBot from './pages/MyBot.jsx'
import BotReplay from './pages/BotReplay.jsx'
import Portfolio from './pages/Portfolio.jsx'
import Markets from './pages/Markets.jsx'
import BotConfig from './pages/BotConfig.jsx'
import Settings from './pages/Settings.jsx'

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route path="/" element={<ProtectedRoute><MyBot /></ProtectedRoute>} />
        <Route path="/replay" element={<ProtectedRoute><BotReplay /></ProtectedRoute>} />
        <Route path="/portfolio" element={<ProtectedRoute><Portfolio /></ProtectedRoute>} />
        <Route path="/markets" element={<ProtectedRoute><Markets /></ProtectedRoute>} />
        <Route path="/bot" element={<ProtectedRoute><BotConfig /></ProtectedRoute>} />
        <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />

        {/* Legacy redirects */}
        <Route path="/dashboard" element={<Navigate to="/portfolio" replace />} />
        <Route path="/activity" element={<Navigate to="/" replace />} />
        <Route path="/trades" element={<Navigate to="/portfolio" replace />} />
        <Route path="/approvals" element={<Navigate to="/portfolio" replace />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  )
}
