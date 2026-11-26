import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

const AdminDashboardPage = lazy(() => import('./features/admin/AdminDashboardPage.jsx'))
const LoginPage = lazy(() => import('./features/auth/LoginPage.jsx'))
const PasswordResetPage = lazy(() => import('./features/auth/PasswordResetPage.jsx'))
const RegisterPage = lazy(() => import('./features/auth/RegisterPage.jsx'))
const VerifyEmailPage = lazy(() => import('./features/auth/VerifyEmailPage.jsx'))
const SimulationPage = lazy(() => import('./features/simulation/SimulationPage.jsx'))
const TrainSearchPage = lazy(() => import('./features/train-search/TrainSearchPage.jsx'))

export default function App() {
  return (
    <Suspense fallback={<main className="p-6 text-sm text-slate-600">Loading रेलPulse…</main>}>
      <Routes>
        <Route path="/" element={<TrainSearchPage />} />
        <Route path="/simulation" element={<SimulationPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/password-reset" element={<PasswordResetPage />} />
        <Route path="/admin-dashboard" element={<AdminDashboardPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
