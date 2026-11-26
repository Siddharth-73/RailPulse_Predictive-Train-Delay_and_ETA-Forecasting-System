import { useState } from 'react'
import { ArrowLeft, KeyRound } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { confirmPasswordReset, requestPasswordReset } from '../../services/api.js'

export default function PasswordResetPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token') || ''
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [passwordConfirmation, setPasswordConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [devLink, setDevLink] = useState('')

  async function handleRequest(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setSuccess('')
    setDevLink('')
    try {
      const data = await requestPasswordReset(email)
      setSuccess(data.detail)
      setDevLink(data.dev_link || '')
    } catch {
      setError('Could not request password reset.')
    } finally {
      setBusy(false)
    }
  }

  async function handleConfirm(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      const data = await confirmPasswordReset({
        token,
        password,
        password_confirmation: passwordConfirmation,
      })
      setSuccess(data.detail)
    } catch (err) {
      setError(err.response?.data?.detail ?? 'Could not reset password. The link may have expired.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="min-h-screen bg-[#f7f8fa] px-4 py-10 text-slate-900">
      <div className="mx-auto max-w-md">
        <Link to="/login" className="mb-6 inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-orange-700">
          <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Back to sign in
        </Link>

        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-5 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-orange-50 text-orange-700">
              <KeyRound aria-hidden="true" className="h-5 w-5" />
            </div>
            <h1 className="text-xl font-bold text-[#071c49]">
              {token ? 'Choose a new password' : 'Reset password'}
            </h1>
          </div>

          {error && <p role="alert" className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
          {success && (
            <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
              <p>{success}</p>
              {devLink && (
                <a href={devLink} className="mt-2 inline-block break-all text-xs font-semibold text-[#071c49] underline">
                  Open password reset link
                </a>
              )}
              {token && (
                <Link to="/login" className="mt-2 inline-block font-semibold text-[#071c49] underline">
                  Sign in now
                </Link>
              )}
            </div>
          )}

          {token ? (
            <form onSubmit={handleConfirm} className="space-y-4">
              <label className="block text-sm font-semibold text-slate-700">
                New password
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500"
                />
              </label>
              <label className="block text-sm font-semibold text-slate-700">
                Confirm new password
                <input
                  type="password"
                  required
                  minLength={8}
                  value={passwordConfirmation}
                  onChange={(e) => setPasswordConfirmation(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500"
                />
              </label>
              <button
                type="submit"
                disabled={busy}
                className="h-11 w-full rounded-xl bg-[#071c49] text-sm font-semibold text-white disabled:opacity-50"
              >
                {busy ? 'Updating…' : 'Update password'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRequest} className="space-y-4">
              <label className="block text-sm font-semibold text-slate-700">
                Account email
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm font-normal outline-none focus:border-orange-500"
                />
              </label>
              <button
                type="submit"
                disabled={busy}
                className="h-11 w-full rounded-xl bg-[#071c49] text-sm font-semibold text-white disabled:opacity-50"
              >
                {busy ? 'Sending…' : 'Send reset link'}
              </button>
            </form>
          )}
        </section>
      </div>
    </main>
  )
}
