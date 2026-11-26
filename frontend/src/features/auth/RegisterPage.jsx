import { useState } from 'react'
import { ArrowLeft, UserPlus } from 'lucide-react'
import { Link } from 'react-router-dom'
import { registerAccount } from '../../services/api.js'

export default function RegisterPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [passwordConfirmation, setPasswordConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [devLink, setDevLink] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setSuccess('')
    setDevLink('')
    try {
      const data = await registerAccount({
        email,
        password,
        password_confirmation: passwordConfirmation,
      })
      setSuccess(data.detail)
      setDevLink(data.dev_link || '')
    } catch (err) {
      const payload = err.response?.data
      const firstField = payload && typeof payload === 'object' ? Object.values(payload).flat()[0] : null
      setError(payload?.detail ?? firstField ?? 'Could not complete registration.')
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
              <UserPlus aria-hidden="true" className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#071c49]">Create account</h1>
              <p className="text-xs text-slate-500">Email verification is required before signing in</p>
            </div>
          </div>

          {error && (
            <p role="alert" className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              {error}
            </p>
          )}
          {success && (
            <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
              <p className="font-semibold">{success}</p>
              {devLink ? (
                <a href={devLink} className="mt-2 inline-block break-all text-xs font-semibold text-[#071c49] underline">
                  Verify email now
                </a>
              ) : (
                <p className="mt-1 text-xs">
                  Check your inbox (or the Django console if using console email backend) for the verification link.
                </p>
              )}
            </div>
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
              Password (min 8 characters)
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
              />
            </label>
            <label className="block text-sm font-semibold text-slate-700">
              Confirm password
              <input
                type="password"
                required
                minLength={8}
                value={passwordConfirmation}
                onChange={(e) => setPasswordConfirmation(e.target.value)}
                className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="h-11 w-full rounded-xl bg-[#071c49] text-sm font-semibold text-white transition hover:bg-[#102e67] disabled:opacity-50"
            >
              {busy ? 'Creating account…' : 'Register'}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-600">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-orange-700 hover:underline">
              Sign in
            </Link>
          </p>
        </section>
      </div>
    </main>
  )
}
