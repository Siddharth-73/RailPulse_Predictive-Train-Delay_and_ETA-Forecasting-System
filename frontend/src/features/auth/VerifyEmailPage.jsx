import { useEffect, useState } from 'react'
import { ArrowLeft, MailCheck } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { resendVerification, verifyEmailToken } from '../../services/api.js'

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const token = searchParams.get('token') || ''
  const [status, setStatus] = useState(token ? 'verifying' : 'idle')
  const [message, setMessage] = useState('')
  const [resendEmail, setResendEmail] = useState('')

  useEffect(() => {
    if (!token) return
    let cancelled = false
    verifyEmailToken(token)
      .then((data) => {
        if (!cancelled) {
          if (data.password_setup_token) {
            navigate(`/password-reset?token=${encodeURIComponent(data.password_setup_token)}`, { replace: true })
            return
          }
          setStatus('success')
          setMessage(data.detail)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setStatus('error')
          setMessage(err.response?.data?.detail ?? 'Verification failed or token expired.')
        }
      })
    return () => { cancelled = true }
  }, [token])

  async function handleResend(event) {
    event.preventDefault()
    setStatus('verifying')
    try {
      const data = await resendVerification(resendEmail)
      setStatus('resent')
      setMessage(data.detail)
    } catch {
      setStatus('error')
      setMessage('Could not resend verification email.')
    }
  }

  return (
    <main className="min-h-screen bg-[#f7f8fa] px-4 py-10 text-slate-900">
      <div className="mx-auto max-w-md">
        <Link to="/" className="mb-6 inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-orange-700">
          <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Back to train search
        </Link>

        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-4 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-orange-50 text-orange-700">
              <MailCheck aria-hidden="true" className="h-5 w-5" />
            </div>
            <h1 className="text-xl font-bold text-[#071c49]">Email verification</h1>
          </div>

          {status === 'verifying' && <p className="text-sm text-slate-600">Verifying your link…</p>}
          {(status === 'success' || status === 'resent') && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
              <p>{message}</p>
              {status === 'success' && (
                <Link to="/password-reset" className="mt-3 inline-block font-semibold text-[#071c49] underline">
                  Set your password
                </Link>
              )}
            </div>
          )}
          {status === 'error' && (
            <p role="alert" className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              {message}
            </p>
          )}

          {status !== 'success' && (
            <form onSubmit={handleResend} className="mt-5 space-y-3 border-t border-slate-100 pt-5">
              <p className="text-xs text-slate-600">Need a new verification link?</p>
              <input
                type="email"
                required
                placeholder="Enter your email"
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                className="h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm outline-none focus:border-orange-500"
              />
              <button
                type="submit"
                className="h-10 w-full rounded-xl border border-slate-300 text-sm font-semibold text-[#071c49] hover:bg-slate-50"
              >
                Resend verification link
              </button>
            </form>
          )}
        </section>
      </div>
    </main>
  )
}
