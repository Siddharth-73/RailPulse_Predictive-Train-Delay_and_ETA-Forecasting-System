import { useState } from 'react'
import { ArrowLeft, LogIn } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext.jsx'
import { loginAccount } from '../../services/api.js'

export default function LoginPage() {
  const { setUser } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const data = await loginAccount({ email, password })
      setUser(data.user)
      navigate(data.user?.role === 'ADMIN' ? '/admin-dashboard' : '/')
    } catch (err) {
      setError(err.response?.data?.detail ?? 'Could not sign in. Check your email and password.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="min-h-screen bg-[#f7f8fa] px-4 py-10 text-slate-900">
      <div className="mx-auto max-w-md">
        <Link to="/" className="mb-6 inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-orange-700">
          <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Back to train search
        </Link>

        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-orange-50 text-orange-700">
              <LogIn aria-hidden="true" className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#071c49]">Sign in to रेलPulse</h1>
              <p className="text-xs text-slate-500">One sign-in for travelers and administrators</p>
            </div>
          </div>

          {error && (
            <p role="alert" className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              {error}
            </p>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <label className="block text-sm font-semibold text-slate-700">
              Email
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
              />
            </label>
            <label className="block text-sm font-semibold text-slate-700">
              Password
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="h-11 w-full rounded-xl bg-[#071c49] text-sm font-semibold text-white transition hover:bg-[#102e67] disabled:opacity-50"
            >
              {busy ? 'Signing in…' : 'Sign in'}
            </button>
          </form>

          <div className="mt-5 flex flex-wrap justify-between gap-2 text-xs text-slate-600">
            <Link to="/register" className="font-semibold text-orange-700 hover:underline">
              Sign up
            </Link>
            <Link to="/password-reset" className="hover:underline">
              Forgot password?
            </Link>
          </div>
        </section>
      </div>
    </main>
  )
}
