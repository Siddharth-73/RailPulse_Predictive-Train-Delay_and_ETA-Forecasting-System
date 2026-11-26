import { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, CirclePause, CirclePlay, RotateCcw, TrainFront } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  getSimulationOptions,
  performSimulationAction,
  startSimulation,
} from '../../services/api.js'

const trainSpeeds = [0.5, 0.75, 1, 1.25, 1.5, 2]
const playbackSpeeds = [1, 2, 5]

function clockTime(value) {
  return new Date(value).toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    timeZone: 'Asia/Kolkata',
  })
}

function StationTimeline({ stations }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <h2 className="text-lg font-bold text-[#071c49]">Route timeline</h2>
      <ol className="mt-5 space-y-0">
        {stations.map((station, index) => {
          const isCurrent = station.status === 'CURRENT'
          const isPassed = station.status === 'PASSED'
          return (
            <li key={`${station.sequence}-${station.station_code}`} className="relative flex min-h-16 gap-4 pb-5 last:min-h-0 last:pb-0">
              {index < stations.length - 1 && (
                <span className={`absolute left-[11px] top-6 h-full w-0.5 ${isPassed ? 'bg-emerald-400' : 'bg-slate-200'}`} />
              )}
              <span className={`relative z-10 mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 ${isCurrent ? 'border-orange-500 bg-orange-500' : isPassed ? 'border-emerald-500 bg-emerald-500' : 'border-slate-300 bg-white'}`}>
                {isCurrent && <span className="h-2 w-2 rounded-full bg-white" />}
              </span>
              <div className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <div>
                  <span className={`font-semibold ${isCurrent ? 'text-orange-800' : 'text-[#071c49]'}`}>
                    {station.station_name}
                  </span>
                  <span className="ml-2 font-mono text-xs text-slate-500">{station.station_code}</span>
                  {isCurrent && <span className="ml-2 text-xs font-semibold uppercase tracking-wide text-orange-700">Train here</span>}
                </div>
                <span className="text-xs text-slate-400">Station {station.sequence}</span>
              </div>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

export default function SimulationPage() {
  const [options, setOptions] = useState([])
  const [scheduleId, setScheduleId] = useState('')
  const [session, setSession] = useState(null)
  const [haltDuration, setHaltDuration] = useState(5)
  const [loadingOptions, setLoadingOptions] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    getSimulationOptions()
      .then((items) => {
        if (!cancelled) {
          setOptions(items)
          if (items.length) setScheduleId(String(items[0].schedule_id))
        }
      })
      .catch(() => {
        if (!cancelled) setError('Could not load simulation schedules. Check that Django is running.')
      })
      .finally(() => {
        if (!cancelled) setLoadingOptions(false)
      })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (!session || session.status !== 'RUNNING') return undefined
    let cancelled = false
    let timer
    const tick = async () => {
      try {
        const updated = await performSimulationAction(session.id, 'advance')
        if (!cancelled) setSession(updated)
      } catch {
        if (!cancelled) setError('Simulation could not advance. Check the Django server connection.')
      } finally {
        if (!cancelled) timer = window.setTimeout(tick, 1000)
      }
    }
    timer = window.setTimeout(tick, 1000)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [session?.id, session?.status])

  async function handleStart(event) {
    event.preventDefault()
    if (!scheduleId) return
    setBusy(true)
    setError('')
    try {
      setSession(await startSimulation(scheduleId))
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? 'Could not start this simulation.')
    } finally {
      setBusy(false)
    }
  }

  async function handleAction(action, details = {}) {
    if (!session) return
    setBusy(true)
    setError('')
    try {
      setSession(await performSimulationAction(session.id, action, details))
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? 'That simulation control could not be applied.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="min-h-screen bg-[#f7f8fa] px-4 py-7 text-slate-900 sm:px-6 sm:py-10">
      <div className="mx-auto max-w-5xl">
        <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <Link to="/" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-orange-700">
            <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Train search
          </Link>
          <span className="font-semibold tracking-tight text-[#071c49]">रेलPulse Simulation</span>
        </header>

        <section className="mb-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-orange-50 text-orange-700">
              <TrainFront aria-hidden="true" className="h-6 w-6" />
            </div>
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.12em] text-orange-700">No live API calls</p>
              <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#071c49] sm:text-3xl">Simulate a train journey</h1>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">
                Simulation uses the saved timetable and creates separate synthetic observations. Train speed changes route progress; playback speed changes how quickly the simulation clock runs.
              </p>
            </div>
          </div>
        </section>

        {error && <div role="alert" className="mb-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">{error}</div>}

        {!session && (
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <h2 className="text-lg font-bold text-[#071c49]">Choose a scheduled train</h2>
            {loadingOptions ? (
              <p className="mt-4 text-sm text-slate-500">Loading available schedules…</p>
            ) : options.length ? (
              <form onSubmit={handleStart} className="mt-5 flex flex-col gap-3 sm:flex-row">
                <label className="flex-1">
                  <span className="sr-only">Train schedule</span>
                  <select value={scheduleId} onChange={(event) => setScheduleId(event.target.value)} className="h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-sm outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100">
                    {options.map((option) => (
                      <option key={option.schedule_id} value={option.schedule_id}>
                        {option.train_number} · {option.train_name} · {option.origin_code} → {option.destination_code}
                      </option>
                    ))}
                  </select>
                </label>
                <button disabled={busy || !scheduleId} className="h-12 rounded-xl bg-[#071c49] px-6 text-sm font-semibold text-white hover:bg-[#102e67] disabled:opacity-50">
                  {busy ? 'Starting…' : 'Start simulation'}
                </button>
              </form>
            ) : (
              <div className="mt-4 rounded-xl bg-slate-50 p-4 text-sm leading-6 text-slate-600">
                <p>No schedules are ready to simulate yet. Add a train, a route with its ordered stations, and scheduled station arrival/departure times in <a href="/admin/" className="font-semibold text-orange-700 underline">Django admin</a>.</p>
                <p className="mt-2">A schedule needs at least two stops, a departure time at its first station, and a time at each following station.</p>
              </div>
            )}
          </section>
        )}

        {session && (
          <>
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <div className="flex flex-wrap items-start justify-between gap-5">
                <div>
                  <div className="flex flex-wrap items-center gap-3">
                    <h2 className="text-xl font-bold text-[#071c49]">{session.train.name}</h2>
                    <span className="rounded-full bg-orange-50 px-3 py-1 font-mono text-sm font-semibold text-orange-800">{session.train.number}</span>
                    <span className={`rounded-full px-3 py-1 text-xs font-bold ${session.status === 'RUNNING' ? 'bg-emerald-50 text-emerald-700' : session.status === 'COMPLETED' ? 'bg-slate-100 text-slate-600' : 'bg-amber-50 text-amber-800'}`}>{session.status}</span>
                  </div>
                  <p className="mt-2 text-sm text-slate-600">{session.route.name} · {session.route.origin_code} → {session.route.destination_code}</p>
                </div>
                <div className="rounded-xl bg-[#071c49] px-5 py-3 text-right text-white">
                  <p className="text-xs uppercase tracking-wide text-slate-300">Simulation clock</p>
                  <p className="mt-1 font-mono text-xl font-semibold">{clockTime(session.simulation_time)}</p>
                </div>
              </div>

              <div className="mt-6 grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs uppercase tracking-wide text-slate-500">Current station</p>
                  <p className="mt-1 font-semibold text-[#071c49]">{session.current_station.station_name}</p>
                  <p className="font-mono text-xs text-slate-500">{session.current_station.station_code}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs uppercase tracking-wide text-slate-500">Next station</p>
                  <p className="mt-1 font-semibold text-[#071c49]">{session.next_station?.station_name ?? 'Journey complete'}</p>
                  {session.next_arrival_eta && <p className="font-mono text-xs text-slate-500">ETA {clockTime(session.next_arrival_eta)}</p>}
                </div>
                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs uppercase tracking-wide text-slate-500">Simulated delay</p>
                  <p className="mt-1 font-semibold text-[#071c49]">{session.current_delay_minutes} min</p>
                  {session.is_halted && <p className="text-xs font-medium text-orange-700">Unexpected halt · {Math.ceil(session.halt_remaining_seconds / 60)} min left</p>}
                </div>
              </div>

              <div className="mt-6 flex flex-wrap gap-2">
                {session.status === 'RUNNING' ? (
                  <button onClick={() => handleAction('pause')} disabled={busy} className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#071c49] px-4 text-sm font-semibold text-white disabled:opacity-50"><CirclePause aria-hidden="true" className="h-4 w-4" /> Pause</button>
                ) : session.status === 'PAUSED' ? (
                  <button onClick={() => handleAction('resume')} disabled={busy} className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#071c49] px-4 text-sm font-semibold text-white disabled:opacity-50"><CirclePlay aria-hidden="true" className="h-4 w-4" /> Resume</button>
                ) : null}
                <button onClick={() => handleAction('reset')} disabled={busy} className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"><RotateCcw aria-hidden="true" className="h-4 w-4" /> Reset</button>
                {session.status !== 'COMPLETED' && session.next_station && (
                  <button onClick={() => handleAction('next_station')} disabled={busy} className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">Next station <ArrowRight aria-hidden="true" className="h-4 w-4" /></button>
                )}
              </div>
            </section>

            <div className="mt-6 grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
              <div className="space-y-6">
                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                  <h2 className="text-lg font-bold text-[#071c49]">Speed controls</h2>
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <label className="block text-sm font-semibold text-slate-700">
                      Train speed vs timetable
                      <select value={session.train_speed_multiplier} onChange={(event) => handleAction('train_speed', { value: Number(event.target.value) })} disabled={busy || session.status === 'COMPLETED'} className="mt-2 h-11 w-full rounded-xl border border-slate-300 bg-white px-3 font-normal outline-none focus:border-orange-500">
                        {trainSpeeds.map((speed) => <option key={speed} value={speed}>{speed}× scheduled pace</option>)}
                      </select>
                    </label>
                    <label className="block text-sm font-semibold text-slate-700">
                      Playback speed
                      <select value={session.playback_speed} onChange={(event) => handleAction('playback_speed', { value: Number(event.target.value) })} disabled={busy || session.status === 'COMPLETED'} className="mt-2 h-11 w-full rounded-xl border border-slate-300 bg-white px-3 font-normal outline-none focus:border-orange-500">
                        {playbackSpeeds.map((speed) => <option key={speed} value={speed}>{speed}× clock</option>)}
                      </select>
                    </label>
                  </div>
                  <p className="mt-3 text-xs leading-5 text-slate-500">Train speed changes how quickly the train reaches scheduled milestones. Playback speed fast-forwards the whole simulation clock.</p>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                  <h2 className="text-lg font-bold text-[#071c49]">Delay and unexpected halt</h2>
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <span className="mr-1 text-sm text-slate-600">Adjust delay</span>
                    <button onClick={() => handleAction('delay', { delta_minutes: -5 })} disabled={busy || session.current_delay_minutes === 0 || session.status === 'COMPLETED'} className="h-9 rounded-lg border border-slate-300 px-3 text-sm font-semibold disabled:opacity-40">−5 min</button>
                    <button onClick={() => handleAction('delay', { delta_minutes: 5 })} disabled={busy || session.status === 'COMPLETED'} className="h-9 rounded-lg border border-slate-300 px-3 text-sm font-semibold disabled:opacity-40">+5 min</button>
                  </div>
                  <div className="mt-5 flex flex-wrap items-end gap-2">
                    <label className="text-sm font-semibold text-slate-700">
                      Halt duration (minutes)
                      <input type="number" min="1" max="180" value={haltDuration} onChange={(event) => setHaltDuration(event.target.value)} disabled={busy || session.status === 'COMPLETED'} className="mt-2 h-10 w-28 rounded-lg border border-slate-300 px-3 font-normal outline-none focus:border-orange-500" />
                    </label>
                    <button onClick={() => handleAction('halt', { duration_minutes: Number(haltDuration) })} disabled={busy || session.status === 'COMPLETED'} className="h-10 rounded-lg bg-orange-600 px-4 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50">{session.is_halted ? 'Change halt' : 'Add halt'}</button>
                    {session.is_halted && <button onClick={() => handleAction('end_halt')} disabled={busy} className="h-10 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 disabled:opacity-50">End halt</button>}
                  </div>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                  <div className="flex items-center justify-between gap-3">
                    <h2 className="text-lg font-bold text-[#071c49]">Latest synthetic observations</h2>
                    <span className="rounded-full bg-violet-50 px-2.5 py-1 text-[10px] font-bold tracking-wide text-violet-700">SIMULATION</span>
                  </div>
                  {session.observations.length ? (
                    <ul className="mt-4 divide-y divide-slate-100">
                      {[...session.observations].reverse().slice(0, 5).map((observation) => (
                        <li key={`${observation.station.code}-${observation.observed_at}`} className="flex flex-wrap justify-between gap-2 py-3 text-sm">
                          <span className="font-medium text-[#071c49]">{observation.station.name} <span className="font-mono text-xs text-slate-500">{observation.station.code}</span></span>
                          <span className="text-slate-500">{clockTime(observation.observed_at)} · {observation.delay_minutes} min delay</span>
                        </li>
                      ))}
                    </ul>
                  ) : <p className="mt-4 text-sm text-slate-500">No station observations yet.</p>}
                </section>
              </div>

              <StationTimeline stations={session.stations} />
            </div>
          </>
        )}
      </div>
    </main>
  )
}
