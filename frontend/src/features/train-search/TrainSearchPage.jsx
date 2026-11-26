import { useState } from 'react'
import { ArrowRight, Clock3, MapPin, RefreshCw, Search, TrainFront } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getLiveTrainStatus, searchTrains } from '../../services/api.js'

function RouteSummary({ schedule }) {
  const { route } = schedule

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm font-semibold">
        <span className="text-[#071c49]">{route.origin.code}</span>
        <ArrowRight aria-hidden="true" className="h-4 w-4 text-orange-500" />
        <span className="text-[#071c49]">{route.destination.code}</span>
        <span className="font-normal text-slate-500">{route.name}</span>
      </div>
      <p className="mt-2 flex items-center gap-1.5 text-xs text-slate-500">
        <MapPin aria-hidden="true" className="h-3.5 w-3.5" />
        {route.origin.name} to {route.destination.name}
        {route.station_count > 0 && ` · ${route.station_count} route stations`}
      </p>
    </div>
  )
}

function TrainCard({ train }) {
  const [liveStatus, setLiveStatus] = useState(null)
  const [trackingState, setTrackingState] = useState('idle')
  const [trackingError, setTrackingError] = useState('')

  async function refreshLiveStatus() {
    setTrackingState('loading')
    setTrackingError('')
    try {
      setLiveStatus(await getLiveTrainStatus(train.train_number))
      setTrackingState('success')
    } catch (error) {
      setTrackingState('error')
      const code = error.response?.data?.code
      if (code === 'monthly_quota_safety_limit') {
        setTrackingError('The monthly live tracking request limit has been reached. Try again next month.')
      } else if (code === 'TRAIN_NOT_RUNNING') {
        setTrackingError('RailRadar could not find a current run for this train. Try again on its operating day.')
      } else {
        setTrackingError(
          error.response?.data?.detail ??
            'Could not retrieve live status. Check the backend connection and RailRadar configuration.',
        )
      }
    }
  }

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div className="flex items-start gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-orange-50 text-orange-700">
          <TrainFront aria-hidden="true" className="h-5 w-5" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 className="text-lg font-bold text-[#071c49]">{train.name}</h2>
            <span className="font-mono text-sm font-semibold text-orange-700">{train.train_number}</span>
          </div>
          {train.category && <p className="mt-1 text-sm text-slate-500">{train.category}</p>}
        </div>
      </div>
      <div className="mt-5 space-y-3">
        {train.schedules.length ? (
          train.schedules.map((schedule) => <RouteSummary key={schedule.id} schedule={schedule} />)
        ) : (
          <p className="rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-600">
            Route and timetable details have not been added yet.
          </p>
        )}
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <button
          type="button"
          onClick={refreshLiveStatus}
          disabled={trackingState === 'loading'}
          className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#071c49] px-4 text-sm font-semibold text-white transition hover:bg-[#102e67] disabled:cursor-wait disabled:opacity-60"
        >
          <RefreshCw aria-hidden="true" className={`h-4 w-4 ${trackingState === 'loading' ? 'animate-spin' : ''}`} />
          {trackingState === 'loading' ? 'Fetching live status…' : liveStatus ? 'Refresh live status' : 'Get live status'}
        </button>

        {trackingState === 'error' && (
          <p role="alert" className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {trackingError}
          </p>
        )}

        {liveStatus && (
          <section aria-label={`Live status for ${train.name}`} className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">Live running status</p>
                <p className="mt-1 text-sm font-semibold capitalize text-[#071c49]">
                  {liveStatus.status?.replaceAll('-', ' ') ?? 'Status unavailable'}
                  {liveStatus.is_live && <span className="ml-2 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-800">Live</span>}
                </p>
              </div>
              {liveStatus.delay_minutes != null && (
                <p className="rounded-xl bg-white px-3 py-2 text-sm font-bold text-[#071c49]">
                  {liveStatus.delay_minutes > 0 ? `${liveStatus.delay_minutes} min late` : liveStatus.delay_minutes < 0 ? `${Math.abs(liveStatus.delay_minutes)} min early` : 'On time'}
                </p>
              )}
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl bg-white p-3">
                <p className="text-xs text-slate-500">Current location</p>
                <p className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-[#071c49]">
                  <MapPin aria-hidden="true" className="h-4 w-4 text-orange-600" />
                  {liveStatus.current_location?.station_name || 'Between stations'}
                  {liveStatus.current_location?.station_code && ` (${liveStatus.current_location.station_code})`}
                </p>
                {liveStatus.current_location?.speed_kmh != null && (
                  <p className="mt-1 text-xs text-slate-500">{Math.round(liveStatus.current_location.speed_kmh)} km/h</p>
                )}
              </div>
              <div className="rounded-xl bg-white p-3">
                <p className="text-xs text-slate-500">Next halt</p>
                <p className="mt-1 text-sm font-semibold text-[#071c49]">
                  {liveStatus.next_station?.name || 'Not reported'}
                  {liveStatus.next_station?.code && ` (${liveStatus.next_station.code})`}
                </p>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <Clock3 aria-hidden="true" className="h-3.5 w-3.5" />
                Provider update: {liveStatus.observed_at ? new Date(liveStatus.observed_at).toLocaleString() : 'time unavailable'}
              </span>
              <span>{liveStatus.served_from_cache ? 'Served from 2-minute cache' : 'Freshly fetched'}</span>
            </div>

            {liveStatus.prediction?.available ? (
              <div className="mt-4 space-y-2">
                <div className="rounded-xl border border-orange-200 bg-orange-50 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-orange-800">Experimental next-station estimate</p>
                  <p className="mt-1 text-sm font-bold text-[#071c49]">
                    {liveStatus.prediction.predicted_arrival_delay_min > 0
                      ? `${liveStatus.prediction.predicted_arrival_delay_min} min predicted delay`
                      : liveStatus.prediction.predicted_arrival_delay_min < 0
                        ? `${Math.abs(liveStatus.prediction.predicted_arrival_delay_min)} min predicted early`
                        : 'Predicted on time'}
                  </p>
                </div>
                {liveStatus.delay_recovery && (
                  <div className="rounded-xl border border-slate-200 bg-white p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">Delay recovery estimate</p>
                    <p className="mt-1 text-sm font-bold text-[#071c49]">
                      {liveStatus.delay_recovery.direction === 'recovery'
                        ? `Expected to recover ${liveStatus.delay_recovery.minutes} min`
                        : liveStatus.delay_recovery.direction === 'additional_delay'
                          ? `Expected to accumulate ${Math.abs(liveStatus.delay_recovery.minutes)} min delay`
                          : 'Expected delay to remain similar'}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">This is an estimate from the current reported delay and the model prediction, not a guarantee.</p>
                  </div>
                )}
              </div>
            ) : (
              <p className="mt-3 text-xs text-slate-500">A next-station estimate is unavailable for this observation.</p>
            )}
          </section>
        )}
      </div>
    </article>
  )
}

export default function TrainSearchPage() {
  const [query, setQuery] = useState('')
  const [searchedQuery, setSearchedQuery] = useState('')
  const [results, setResults] = useState([])
  const [count, setCount] = useState(0)
  const [status, setStatus] = useState('idle')
  const [error, setError] = useState('')

  async function handleSearch(event) {
    event.preventDefault()
    const cleanQuery = query.trim()
    if (!cleanQuery) return

    setSearchedQuery(cleanQuery)
    setStatus('loading')
    setError('')
    try {
      const data = await searchTrains(cleanQuery)
      setResults(data.results)
      setCount(data.count)
      setStatus('success')
    } catch (requestError) {
      setResults([])
      setStatus('error')
      setError(
        requestError.response?.data?.detail ??
          'Could not reach the train search service. Check that the Django server is running.',
      )
    }
  }

  return (
    <main className="min-h-screen bg-[#f7f8fa] px-4 py-8 text-slate-900 sm:px-6 sm:py-12">
      <div className="mx-auto max-w-3xl">
        <header className="mb-8 flex items-center justify-between gap-4">
          <Link to="/" aria-label="रेलPulse home" className="block w-40 sm:w-48">
            <img src="/railpulse-logo.png" alt="रेलPulse" className="w-full" />
          </Link>
          <nav className="flex items-center gap-5">
            <Link to="/simulation" className="text-sm font-medium text-slate-600 hover:text-orange-700">Simulation</Link>
            <a href="/admin/" className="text-sm font-medium text-slate-600 hover:text-orange-700">Admin</a>
          </nav>
        </header>

        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
          <div className="mb-6 flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-orange-50 text-orange-700">
              <TrainFront aria-hidden="true" className="h-6 w-6" />
            </div>
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.12em] text-orange-700">Train search</p>
              <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#071c49] sm:text-3xl">
                Find your train
              </h1>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Search the railway records by train number, train name, route, or station code.
              </p>
            </div>
          </div>

          <form onSubmit={handleSearch} className="flex flex-col gap-3 sm:flex-row">
            <label className="relative flex-1">
              <span className="sr-only">Train number, name, route, or station code</span>
              <Search aria-hidden="true" className="absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                maxLength={100}
                placeholder="e.g. 12951, Rajdhani, NDLS"
                className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-12 pr-4 text-sm outline-none transition placeholder:text-slate-400 focus:border-orange-500 focus:ring-4 focus:ring-orange-100"
              />
            </label>
            <button
              type="submit"
              disabled={!query.trim() || status === 'loading'}
              className="h-12 rounded-xl bg-[#071c49] px-6 text-sm font-semibold text-white transition hover:bg-[#102e67] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {status === 'loading' ? 'Searching…' : 'Search trains'}
            </button>
          </form>
        </section>

        <section aria-live="polite" className="mt-6 space-y-4">
          {status === 'idle' && (
            <p className="px-1 text-sm text-slate-500">Enter a train number or name to begin.</p>
          )}
          {status === 'error' && (
            <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              {error}
            </div>
          )}
          {status === 'success' && count === 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm leading-6 text-slate-600">
              <p className="font-semibold text-[#071c49]">No trains matched “{searchedQuery}”.</p>
              <p className="mt-1">Try a train number, full or partial name, route name, or station code.</p>
              <p className="mt-3">Railway records can be added in the <a className="font-semibold text-orange-700 underline" href="/admin/">Django admin</a>.</p>
            </div>
          )}
          {status === 'success' && count > 0 && (
            <>
              <p className="px-1 text-sm text-slate-500">
                {count > results.length ? `Showing ${results.length} of ${count}` : `${count}`} result{count === 1 ? '' : 's'} for “{searchedQuery}”
              </p>
              {results.map((train) => <TrainCard key={train.id} train={train} />)}
            </>
          )}
        </section>

        <footer className="mt-10 text-center text-xs text-slate-400">
          रेलPulse · Train records are managed by the application administrator.
        </footer>
      </div>
    </main>
  )
}
