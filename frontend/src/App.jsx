import { Navigate, Route, Routes } from 'react-router-dom'
import AdminDashboardPage from './features/admin/AdminDashboardPage.jsx'
import LoginPage from './features/auth/LoginPage.jsx'
import PasswordResetPage from './features/auth/PasswordResetPage.jsx'
import RegisterPage from './features/auth/RegisterPage.jsx'
import VerifyEmailPage from './features/auth/VerifyEmailPage.jsx'
import SimulationPage from './features/simulation/SimulationPage.jsx'
import TrainSearchPage from './features/train-search/TrainSearchPage.jsx'

export default function App() {
  return (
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
  )
}
