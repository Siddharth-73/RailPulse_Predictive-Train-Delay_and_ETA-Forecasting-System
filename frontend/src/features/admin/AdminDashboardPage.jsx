import { useCallback, useEffect, useState } from 'react'
import { Activity, Database, Download, ShieldAlert, TrainFront, Users } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import Navbar from '../../components/Navbar.jsx'
import {
  getAdminAnalyticsSummary,
  importTrainFromRailRadar,
  seedTrainsFromParquet,
  toggleTrainActive,
  toggleUserActive,
} from '../../services/api.js'

export default function AdminDashboardPage() {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionMessage, setActionMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [importNumber, setImportNumber] = useState('')
  const [trainFilter, setTrainFilter] = useState('')
  const [busy, setBusy] = useState(false)

  const loadSummary = useCallback(async () => {
    try {
      const data = await getAdminAnalyticsSummary()
      setSummary(data)
      setError('')
    } catch (err) {
      setError(
        err.response?.status === 403
          ? 'Administrator access is required. Sign in with the configured ADMIN_EMAIL account.'
          : 'Could not load admin dashboard.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadSummary()
  }, [loadSummary])

  async function handleSeedParquet() {
    setBusy(true)
    setActionMessage('')
    setActionError('')
    try {
      const res = await seedTrainsFromParquet(50)
      setActionMessage(`Imported ${res.created_trains} trains from ${res.source_file} (0 RailRadar API calls used).`)
      await loadSummary()
    } catch (err) {
      setActionError(err.response?.data?.detail ?? 'Could not seed trains from Parquet.')
    } finally {
      setBusy(false)
    }
  }

  async function handleImportRailRadar(event) {
    event.preventDefault()
    if (!importNumber.trim()) return
    setBusy(true)
    setActionMessage('')
    setActionError('')
    try {
      const res = await importTrainFromRailRadar(importNumber.trim())
      setActionMessage(`Imported/refreshed train ${res.train_number} from RailRadar.`)
      setImportNumber('')
      await loadSummary()
    } catch (err) {
      setActionError(err.response?.data?.detail ?? 'Could not import train from RailRadar.')
    } finally {
      setBusy(false)
    }
  }

  async function handleToggleTrain(id) {
    setBusy(true)
    try {
      await toggleTrainActive(id)
      await loadSummary()
    } catch (err) {
      setActionError(err.response?.data?.detail ?? 'Could not update train status.')
    } finally {
      setBusy(false)
    }
  }

  async function handleToggleUser(id) {
    setBusy(true)
    try {
      await toggleUserActive(id)
      await loadSummary()
    } catch (err) {
      setActionError(err.response?.data?.detail ?? 'Could not update user status.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#f1f5f9] text-slate-900">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">

        <h1 className="text-2xl font-bold text-[#071c49]">Admin Dashboard</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage trains, users, RailRadar API quota, ML model telemetry, and system activity in one place.
        </p>

        {loading && <p className="mt-6 text-sm text-slate-500">Loading dashboard…</p>}

        {error && (
          <div role="alert" className="mt-6 flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-800">
            <ShieldAlert aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
            <div>
              <p className="font-semibold">{error}</p>
              <p className="mt-1 text-xs">
                <Link to="/login" className="underline">Sign in</Link> with your administrator account.
              </p>
            </div>
          </div>
        )}

        {summary && (
          <div className="mt-6 space-y-6">
            {actionMessage && (
              <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
                {actionMessage}
              </p>
            )}
            {actionError && (
              <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                {actionError}
              </p>
            )}

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  RailRadar Quota ({summary.api_usage.month})
                </p>
                <p className="mt-2 text-2xl font-bold text-[#071c49]">
                  {summary.api_usage.used} / {summary.api_usage.safety_limit}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.api_usage.remaining} remaining before safety cap (plan: {summary.api_usage.monthly_quota})
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Railway Records</p>
                <p className="mt-2 text-2xl font-bold text-[#071c49]">{summary.counts.trains} trains</p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.counts.stations} stations · {summary.counts.schedules} schedules
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Observations</p>
                <p className="mt-2 text-2xl font-bold text-[#071c49]">
                  {summary.counts.live_observations} live
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.counts.simulation_observations} simulation · {summary.counts.active_tracking_sessions} active viewers
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">ETA Predictions</p>
                <p className="mt-2 text-2xl font-bold text-[#071c49]">{summary.counts.eta_predictions}</p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.counts.live_predictions} live · {summary.counts.simulation_predictions} simulation
                </p>
              </div>
            </div>

            <section className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="text-base font-bold text-[#071c49]">Populate Train Database</h2>
                  <p className="text-xs text-slate-500">
                    Seed 50 real schedules from local Parquet data (0 RailRadar calls) or import a specific train from RailRadar (1 call).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleSeedParquet}
                  disabled={busy}
                  className="inline-flex h-10 items-center gap-2 rounded-xl bg-emerald-700 px-4 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                >
                  <Download aria-hidden="true" className="h-4 w-4" />
                  Seed 50 trains (0 API calls)
                </button>
              </div>
              <form onSubmit={handleImportRailRadar} className="mt-4 flex flex-col gap-2 sm:flex-row">
                <input
                  value={importNumber}
                  onChange={(e) => setImportNumber(e.target.value)}
                  placeholder="Train number (e.g. 12951)"
                  className="h-10 w-full rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-orange-500 sm:w-60"
                />
                <button
                  type="submit"
                  disabled={busy || !importNumber.trim()}
                  className="h-10 w-full rounded-xl bg-[#071c49] px-4 text-xs font-semibold text-white hover:bg-[#102e67] disabled:opacity-50 sm:w-auto"
                >
                  Import from RailRadar (1 call)
                </button>
              </form>
            </section>

            {summary.active_model && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex items-center gap-2">
                  <Activity aria-hidden="true" className="h-5 w-5 text-orange-600" />
                  <h2 className="text-base font-bold text-[#071c49]">Active ML Model: {summary.active_model.version}</h2>
                </div>
                <div className="mt-3 grid gap-3 text-xs sm:grid-cols-4">
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">Holdout MAE</p>
                    <p className="mt-1 font-bold text-[#071c49]">{summary.active_model.metrics?.holdout_mae_minutes} min</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">Baseline MAE</p>
                    <p className="mt-1 font-bold text-[#071c49]">{summary.active_model.metrics?.baseline_mae_minutes} min</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">80% Conformal Width</p>
                    <p className="mt-1 font-bold text-[#071c49]">±{summary.active_model.metrics?.conformal_80_half_width_minutes} min</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">Holdout Coverage</p>
                    <p className="mt-1 font-bold text-[#071c49]">
                      {summary.active_model.metrics?.conformal_80_holdout_coverage != null
                        ? `${(summary.active_model.metrics.conformal_80_holdout_coverage * 100).toFixed(1)}%`
                        : 'N/A'}
                    </p>
                  </div>
                </div>
              </section>
            )}

            <div className="grid gap-6 lg:grid-cols-2">
              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <TrainFront aria-hidden="true" className="h-4 w-4 text-orange-600" />
                    <h2 className="text-base font-bold text-[#071c49]">Trains ({summary.counts.trains} active)</h2>
                  </div>
                  <span className="text-xs text-slate-500">
                    {summary.trains?.length ?? 0} total listed
                  </span>
                </div>
                <input
                  type="text"
                  value={trainFilter}
                  onChange={(e) => setTrainFilter(e.target.value)}
                  placeholder="Filter trains by number, name, or category..."
                  className="mb-3 h-9 w-full rounded-xl border border-slate-300 px-3 text-xs outline-none focus:border-orange-500"
                />
                {summary.trains?.length ? (
                  <div className="max-h-80 overflow-x-auto overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="sticky top-0 bg-white">
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="py-2 pr-2">Number</th>
                          <th className="py-2 pr-2">Name</th>
                          <th className="py-2 pr-2">Category</th>
                          <th className="py-2 text-right">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {summary.trains
                          .filter((t) => {
                            const q = trainFilter.trim().toLowerCase()
                            return (
                              !q ||
                              t.train_number.toLowerCase().includes(q) ||
                              t.name.toLowerCase().includes(q) ||
                              (t.category || '').toLowerCase().includes(q)
                            )
                          })
                          .map((t) => (
                          <tr key={t.id}>
                            <td className="py-2 pr-2 font-mono font-semibold text-[#071c49]">{t.train_number}</td>
                            <td className="py-2 pr-2">{t.name}</td>
                            <td className="py-2 pr-2 text-slate-500">{t.category || '—'}</td>
                            <td className="py-2 text-right">
                              <button
                                type="button"
                                onClick={() => handleToggleTrain(t.id)}
                                disabled={busy}
                                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                  t.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'
                                }`}
                              >
                                {t.is_active ? 'Active' : 'Inactive'}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No trains in database yet. Click “Seed 50 trains” above.</p>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="mb-3 flex items-center gap-2">
                  <Users aria-hidden="true" className="h-4 w-4 text-orange-600" />
                  <h2 className="text-base font-bold text-[#071c49]">Users ({summary.counts.users})</h2>
                </div>
                {summary.users?.length ? (
                  <div className="max-h-72 overflow-x-auto overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="py-2 pr-2">Email</th>
                          <th className="py-2 pr-2">Role</th>
                          <th className="py-2 text-right">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {summary.users.map((u) => (
                          <tr key={u.id}>
                            <td className="py-2 pr-2 font-medium text-[#071c49]">{u.email}</td>
                            <td className="py-2 pr-2">{u.role}</td>
                            <td className="py-2 text-right">
                              <button
                                type="button"
                                onClick={() => handleToggleUser(u.id)}
                                disabled={busy || u.role === 'ADMIN'}
                                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                  u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'
                                } disabled:opacity-60`}
                              >
                                {u.is_active ? 'Active' : 'Inactive'}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No users registered.</p>
                )}
              </section>
            </div>

            {summary.api_usage.daily_series.length > 0 && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5">
                <h2 className="text-base font-bold text-[#071c49]">Daily RailRadar API Requests</h2>
                <div className="mt-4 h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={summary.api_usage.daily_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="success" name="Success" fill="#059669" />
                      <Bar dataKey="error" name="Error" fill="#e11d48" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}

            <section className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="mb-3 flex items-center gap-2">
                <Database aria-hidden="true" className="h-4 w-4 text-slate-600" />
                <h2 className="text-base font-bold text-[#071c49]">Recent RailRadar API Logs</h2>
              </div>
              {summary.api_usage.recent_logs.length ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        <th className="py-2 pr-3">Time</th>
                        <th className="py-2 pr-3">Train</th>
                        <th className="py-2 pr-3">Result</th>
                        <th className="py-2 pr-3">HTTP</th>
                        <th className="py-2 pr-3">Latency</th>
                        <th className="py-2">Remaining</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {summary.api_usage.recent_logs.map((log) => (
                        <tr key={log.id}>
                          <td className="py-2 pr-3 text-slate-600">{new Date(log.requested_at).toLocaleString()}</td>
                          <td className="py-2 pr-3 font-mono font-semibold text-[#071c49]">{log.train_number}</td>
                          <td className="py-2 pr-3">{log.result}</td>
                          <td className="py-2 pr-3">{log.http_status ?? '—'}</td>
                          <td className="py-2 pr-3">{log.response_time_ms != null ? `${log.response_time_ms} ms` : '—'}</td>
                          <td className="py-2">{log.remaining_month ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-xs text-slate-500">No RailRadar requests logged yet.</p>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  )
}
