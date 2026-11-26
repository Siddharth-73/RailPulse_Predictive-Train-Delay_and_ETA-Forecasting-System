import { useEffect, useState } from 'react'
import { ArrowRight, CirclePause, CirclePlay, RotateCcw, TrainFront } from 'lucide-react'
import DelayPropagationChart from '../../components/DelayPropagationChart.jsx'
import Navbar from '../../components/Navbar.jsx'
import PredictionInsightsCard from '../../components/PredictionInsightsCard.jsx'
import RouteMap from '../../components/RouteMap.jsx'
import RouteTimeline from '../../components/RouteTimeline.jsx'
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

export default function SimulationPage() {
  const [options, setOptions] = useState([])
  const [optionFilter, setOptionFilter] = useState('')
  const [scheduleId, setScheduleId] = useState('')
  const [session, setSession] = useState(null)
  const [haltDuration, setHaltDuration] = useState(5)
  const [loadingOptions, setLoadingOptions] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('timeline')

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

  const tabClass = (tab) =>
    `rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
      activeTab === tab
        ? 'bg-[#071c49] text-white'
        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
    }`

  return (
    <div className="min-h-screen bg-[#f1f5f9] text-slate-900">
      <Navbar />

      <main className="mx-auto max-w-6xl px-4 py-7 sm:px-6 sm:py-9">
        {error && (
          <div role="alert" className="mb-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            {error}
          </div>
        )}

        {!session && (
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <div className="flex items-start gap-4">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-[#071c49] text-orange-400">
                <TrainFront aria-hidden="true" className="h-6 w-6" />
              </div>
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.14em] text-orange-600">
                  Offline Simulation Mode · 0 Live API Calls
                </p>
                <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#071c49] sm:text-3xl">
                  Simulate a train journey
                </h1>
                <p className="mt-1.5 max-w-2xl text-sm text-slate-600">
                  Experiment with delays, unexpected halts, and speeds on real timetables. Synthetic observations are processed by the same ML ETA engine and kept separate from live data.
                </p>
              </div>
            </div>

            {loadingOptions ? (
              <p className="mt-6 text-sm text-slate-500">Loading available schedules…</p>
            ) : options.length ? (
              <div className="mt-6 space-y-3">
                <input
                  type="text"
                  value={optionFilter}
                  onChange={(e) => {
                    const val = e.target.value
                    setOptionFilter(val)
                    const q = val.trim().toLowerCase()
                    const matched = options.filter(
                      (o) =>
                        !q ||
                        o.train_number.toLowerCase().includes(q) ||
                        o.train_name.toLowerCase().includes(q) ||
                        o.origin_code.toLowerCase().includes(q) ||
                        o.destination_code.toLowerCase().includes(q),
                    )
                    if (matched.length && !matched.some((m) => String(m.schedule_id) === String(scheduleId))) {
                      setScheduleId(String(matched[0].schedule_id))
                    }
                  }}
                  placeholder="Search trains by number, name, or station code (e.g. 12951, NDLS, MMCT)..."
                  className="h-11 w-full rounded-xl border border-slate-300 bg-white px-4 text-sm outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
                />
                <form onSubmit={handleStart} className="flex flex-col gap-3 sm:flex-row">
                  <label className="flex-1">
                    <span className="sr-only">Train schedule</span>
                    <select
                      value={scheduleId}
                      onChange={(event) => setScheduleId(event.target.value)}
                      className="h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-sm outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
                    >
                      {options
                        .filter((o) => {
                          const q = optionFilter.trim().toLowerCase()
                          return (
                            !q ||
                            o.train_number.toLowerCase().includes(q) ||
                            o.train_name.toLowerCase().includes(q) ||
                            o.origin_code.toLowerCase().includes(q) ||
                            o.destination_code.toLowerCase().includes(q)
                          )
                        })
                        .map((option) => (
                          <option key={option.schedule_id} value={option.schedule_id}>
                            {option.train_number} · {option.train_name} · {option.origin_code} → {option.destination_code}
                          </option>
                        ))}
                    </select>
                  </label>
                  <button
                    disabled={busy || !scheduleId}
                    className="h-12 rounded-xl bg-[#071c49] px-6 text-sm font-semibold text-white hover:bg-[#102e67] disabled:opacity-50"
                  >
                    {busy ? 'Starting…' : 'Start simulation'}
                  </button>
                </form>
              </div>
            ) : (
              <p className="mt-6 rounded-xl bg-slate-50 p-4 text-sm text-slate-600">
                No schedules available yet. Sign in as Admin to seed trains from Parquet or search a live train first.
              </p>
            )}
          </section>
        )}

        {session && (
          <div className="space-y-6">
            {/* Top Status Banner */}
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-5">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="rounded-md bg-[#071c49] px-2.5 py-1 font-mono text-xs font-bold text-white">
                      {session.train.number}
                    </span>
                    <h1 className="text-xl font-bold text-[#071c49]">{session.train.name}</h1>
                    <span
                      className={`rounded-full px-3 py-0.5 text-xs font-bold ${
                        session.status === 'RUNNING'
                          ? 'bg-emerald-50 text-emerald-700'
                          : session.status === 'COMPLETED'
                            ? 'bg-slate-100 text-slate-600'
                            : 'bg-amber-50 text-amber-800'
                      }`}
                    >
                      {session.status}
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm text-slate-600">
                    {session.route.origin_code} → {session.route.destination_code} · {session.route.name}
                  </p>
                </div>
                <div className="w-full rounded-xl bg-[#071c49] px-4 py-2.5 text-left text-white sm:w-auto sm:px-5 sm:py-3 sm:text-right">
                  <p className="text-[11px] uppercase tracking-wide text-slate-300">Simulation clock</p>
                  <p className="mt-0.5 font-mono text-lg font-semibold sm:text-xl">{clockTime(session.simulation_time)}</p>
                </div>
              </div>

              <div className="mt-5 grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <p className="text-xs uppercase tracking-wide text-slate-500">Current station</p>
                  <p className="mt-1 font-semibold text-[#071c49]">{session.current_station.station_name}</p>
                  <p className="font-mono text-xs text-slate-500">{session.current_station.station_code}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <p className="text-xs uppercase tracking-wide text-slate-500">Next station</p>
                  <p className="mt-1 font-semibold text-[#071c49]">
                    {session.next_station?.station_name ?? 'Journey complete'}
                  </p>
                  {session.next_arrival_eta && (
                    <p className="font-mono text-xs text-slate-500">Sim ETA {clockTime(session.next_arrival_eta)}</p>
                  )}
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <p className="text-xs uppercase tracking-wide text-slate-500">Simulated delay</p>
                  <p className="mt-1 font-semibold text-[#071c49]">{session.current_delay_minutes} min</p>
                  {session.is_halted && (
                    <p className="text-xs font-medium text-orange-700">
                      Unexpected halt · {Math.ceil(session.halt_remaining_seconds / 60)} min left
                    </p>
                  )}
                </div>
              </div>

              <div className="mt-5 flex flex-wrap gap-2">
                {session.status === 'RUNNING' ? (
                  <button
                    onClick={() => handleAction('pause')}
                    disabled={busy}
                    className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#071c49] px-4 text-sm font-semibold text-white disabled:opacity-50"
                  >
                    <CirclePause aria-hidden="true" className="h-4 w-4" /> Pause
                  </button>
                ) : session.status === 'PAUSED' ? (
                  <button
                    onClick={() => handleAction('resume')}
                    disabled={busy}
                    className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#071c49] px-4 text-sm font-semibold text-white disabled:opacity-50"
                  >
                    <CirclePlay aria-hidden="true" className="h-4 w-4" /> Resume
                  </button>
                ) : null}
                <button
                  onClick={() => handleAction('reset')}
                  disabled={busy}
                  className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  <RotateCcw aria-hidden="true" className="h-4 w-4" /> Reset
                </button>
                {session.status !== 'COMPLETED' && session.next_station && (
                  <button
                    onClick={() => handleAction('next_station')}
                    disabled={busy}
                    className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    Next station <ArrowRight aria-hidden="true" className="h-4 w-4" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setSession(null)}
                  className="ml-auto h-10 rounded-lg border border-slate-300 px-4 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                >
                  Change train
                </button>
              </div>
            </section>

            {/* Prediction Insights (Always Visible Above the Fold!) */}
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
              <h2 className="text-base font-bold text-[#071c49]">
                Central ETA Forecast, Conformal Interval & Delay Recovery
              </h2>
              <PredictionInsightsCard
                prediction={session.prediction}
                delayRecovery={session.delay_recovery}
                source="SIMULATION"
              />
            </section>

            <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
              {/* Left: Controls & Observations */}
              <div className="space-y-6">
                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h2 className="text-base font-bold text-[#071c49]">Speed controls</h2>
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <label className="block text-xs font-semibold text-slate-700">
                      Train speed vs timetable
                      <select
                        value={session.train_speed_multiplier}
                        onChange={(event) => handleAction('train_speed', { value: Number(event.target.value) })}
                        disabled={busy || session.status === 'COMPLETED'}
                        className="mt-1.5 h-10 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-normal outline-none focus:border-orange-500"
                      >
                        {trainSpeeds.map((speed) => (
                          <option key={speed} value={speed}>
                            {speed}× scheduled pace
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="block text-xs font-semibold text-slate-700">
                      Playback speed
                      <select
                        value={session.playback_speed}
                        onChange={(event) => handleAction('playback_speed', { value: Number(event.target.value) })}
                        disabled={busy || session.status === 'COMPLETED'}
                        className="mt-1.5 h-10 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-normal outline-none focus:border-orange-500"
                      >
                        {playbackSpeeds.map((speed) => (
                          <option key={speed} value={speed}>
                            {speed}× clock
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h2 className="text-base font-bold text-[#071c49]">Delay and unexpected halt</h2>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <span className="mr-1 text-xs text-slate-600">Adjust delay</span>
                    <button
                      onClick={() => handleAction('delay', { delta_minutes: -5 })}
                      disabled={busy || session.current_delay_minutes === 0 || session.status === 'COMPLETED'}
                      className="h-9 rounded-lg border border-slate-300 px-3 text-xs font-semibold disabled:opacity-40"
                    >
                      −5 min
                    </button>
                    <button
                      onClick={() => handleAction('delay', { delta_minutes: 5 })}
                      disabled={busy || session.status === 'COMPLETED'}
                      className="h-9 rounded-lg border border-slate-300 px-3 text-xs font-semibold disabled:opacity-40"
                    >
                      +5 min
                    </button>
                  </div>
                  <div className="mt-4 flex flex-wrap items-end gap-2">
                    <label className="text-xs font-semibold text-slate-700">
                      Halt duration (min)
                      <input
                        type="number"
                        min="1"
                        max="180"
                        value={haltDuration}
                        onChange={(event) => setHaltDuration(event.target.value)}
                        disabled={busy || session.status === 'COMPLETED'}
                        className="mt-1.5 block h-10 w-24 rounded-lg border border-slate-300 px-3 text-sm font-normal outline-none focus:border-orange-500"
                      />
                    </label>
                    <button
                      onClick={() => handleAction('halt', { duration_minutes: Number(haltDuration) })}
                      disabled={busy || session.status === 'COMPLETED'}
                      className="h-10 rounded-lg bg-orange-600 px-4 text-xs font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
                    >
                      {session.is_halted ? 'Change halt' : 'Add halt'}
                    </button>
                    {session.is_halted && (
                      <button
                        onClick={() => handleAction('end_halt')}
                        disabled={busy}
                        className="h-10 rounded-lg border border-slate-300 px-4 text-xs font-semibold text-slate-700 disabled:opacity-50"
                      >
                        End halt
                      </button>
                    )}
                  </div>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center justify-between gap-3">
                    <h2 className="text-base font-bold text-[#071c49]">Latest synthetic observations</h2>
                    <span className="rounded-full bg-violet-50 px-2.5 py-1 text-[10px] font-bold tracking-wide text-violet-700">
                      SIMULATION
                    </span>
                  </div>
                  {session.observations.length ? (
                    <ul className="mt-3 divide-y divide-slate-100">
                      {[...session.observations]
                        .reverse()
                        .slice(0, 5)
                        .map((observation) => (
                          <li
                            key={`${observation.station.code}-${observation.observed_at}`}
                            className="flex flex-wrap justify-between gap-2 py-2.5 text-xs"
                          >
                            <span className="font-medium text-[#071c49]">
                              {observation.station.name}{' '}
                              <span className="font-mono text-slate-500">{observation.station.code}</span>
                            </span>
                            <span className="text-slate-500">
                              {clockTime(observation.observed_at)} · {observation.delay_minutes} min delay
                            </span>
                          </li>
                        ))}
                    </ul>
                  ) : (
                    <p className="mt-3 text-xs text-slate-500">No station observations yet.</p>
                  )}
                </section>
              </div>

              {/* Right: Tabbed Route Timeline / Delay Propagation Chart / Route Map */}
              <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
                <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <h2 className="text-base font-bold text-[#071c49]">Route & Delay Intelligence</h2>
                  <div className="grid grid-cols-3 gap-1.5 sm:flex sm:flex-wrap">
                    <button type="button" onClick={() => setActiveTab('timeline')} className={tabClass('timeline')}>
                      Route Timeline
                    </button>
                    <button type="button" onClick={() => setActiveTab('chart')} className={tabClass('chart')}>
                      Delay Chart
                    </button>
                    <button type="button" onClick={() => setActiveTab('map')} className={tabClass('map')}>
                      Route Map
                    </button>
                  </div>
                </div>

                {activeTab === 'timeline' && <RouteTimeline stations={session.delay_propagation} />}
                {activeTab === 'chart' && <DelayPropagationChart stations={session.delay_propagation} />}
                {activeTab === 'map' && <RouteMap stations={session.delay_propagation} />}
              </section>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
