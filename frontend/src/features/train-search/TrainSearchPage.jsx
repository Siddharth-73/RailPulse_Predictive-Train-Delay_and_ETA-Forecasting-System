import { useEffect, useState } from 'react'
import { ArrowRight, History, MapPin, RefreshCw, Search, TrainFront } from 'lucide-react'
import DelayPropagationChart from '../../components/DelayPropagationChart.jsx'
import Navbar from '../../components/Navbar.jsx'
import PredictionInsightsCard from '../../components/PredictionInsightsCard.jsx'
import RouteMap from '../../components/RouteMap.jsx'
import RouteTimeline from '../../components/RouteTimeline.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import {
  getLiveTrainStatus,
  getRecentSearches,
  searchTrains,
  sendTrackingHeartbeat,
  stopTrackingView,
} from '../../services/api.js'

function RouteSummary({ schedule }) {
  const { route } = schedule

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-semibold">
        <span className="text-[#071c49]">{route.origin.code}</span>
        <ArrowRight aria-hidden="true" className="h-4 w-4 text-orange-500" />
        <span className="text-[#071c49]">{route.destination.code}</span>
        <span className="font-normal text-slate-500">{route.name}</span>
      </div>
      <p className="mt-1.5 flex items-center gap-1.5 text-xs text-slate-500">
        <MapPin aria-hidden="true" className="h-3.5 w-3.5" />
        {route.origin.name} to {route.destination.name}
        {route.station_count > 0 && ` · ${route.station_count} stations`}
      </p>
    </div>
  )
}

function TrainCard({ train, initialLiveStatus = null }) {
  const [liveStatus, setLiveStatus] = useState(initialLiveStatus)
  const [trackingState, setTrackingState] = useState(initialLiveStatus ? 'success' : 'idle')
  const [trackingError, setTrackingError] = useState('')
  const [activeTab, setActiveTab] = useState('timeline')

  useEffect(() => {
    if (!liveStatus) return undefined
    const interval = window.setInterval(() => {
      sendTrackingHeartbeat(train.train_number).catch(() => {})
      getLiveTrainStatus(train.train_number).then(setLiveStatus).catch(() => {})
    }, 60000)
    return () => {
      window.clearInterval(interval)
      stopTrackingView(train.train_number).catch(() => {})
    }
  }, [Boolean(liveStatus), train.train_number])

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

  const tabClass = (tab) =>
    `rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
      activeTab === tab
        ? 'bg-[#071c49] text-white'
        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
    }`

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-orange-50 text-orange-700 sm:h-11 sm:w-11">
            <TrainFront aria-hidden="true" className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
              <span className="rounded-md bg-[#071c49] px-2 py-0.5 font-mono text-xs font-bold text-white">
                {train.train_number}
              </span>
              <h2 className="text-base font-bold text-[#071c49] sm:text-lg">{train.name}</h2>
            </div>
            {train.category && <p className="mt-1 text-xs font-medium text-slate-500">{train.category}</p>}
          </div>
        </div>

        <button
          type="button"
          onClick={refreshLiveStatus}
          disabled={trackingState === 'loading'}
          className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl bg-orange-600 px-4 text-xs font-semibold text-white transition hover:bg-orange-700 disabled:cursor-wait disabled:opacity-60 sm:w-auto"
        >
          <RefreshCw aria-hidden="true" className={`h-4 w-4 ${trackingState === 'loading' ? 'animate-spin' : ''}`} />
          {trackingState === 'loading' ? 'Fetching…' : liveStatus ? 'Refresh live' : 'Track Live'}
        </button>
      </div>

      <div className="mt-4 space-y-2.5">
        {train.schedules.length ? (
          train.schedules.map((schedule) => <RouteSummary key={schedule.id} schedule={schedule} />)
        ) : (
          <p className="rounded-xl bg-slate-50 px-4 py-3 text-xs text-slate-600">
            Route and timetable details have not been added yet.
          </p>
        )}
      </div>

      {trackingState === 'error' && (
        <p role="alert" className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {trackingError}
        </p>
      )}

      {liveStatus && (
        <section aria-label={`Live status for ${train.name}`} className="mt-5 border-t border-slate-100 pt-5">
          <div className="rounded-2xl bg-[#071c49] p-4 text-white">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-orange-300">
                  Live running status
                </p>
                <p className="mt-0.5 text-base font-bold capitalize">
                  {liveStatus.status?.replaceAll('-', ' ') ?? 'Status unavailable'}
                  {liveStatus.is_live && (
                    <span className="ml-2 rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-300">
                      Live
                    </span>
                  )}
                </p>
              </div>
              {liveStatus.delay_minutes != null && (
                <span
                  className={`rounded-xl px-3 py-1.5 text-sm font-bold ${
                    liveStatus.delay_minutes > 0
                      ? 'bg-rose-500 text-white'
                      : 'bg-emerald-500 text-white'
                  }`}
                >
                  {liveStatus.delay_minutes > 0
                    ? `${liveStatus.delay_minutes} min late`
                    : liveStatus.delay_minutes < 0
                      ? `${Math.abs(liveStatus.delay_minutes)} min early`
                      : 'On time'}
                </span>
              )}
            </div>

            <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
              <div className="rounded-xl bg-white/10 p-3">
                <p className="text-[11px] text-slate-300">Current location</p>
                <p className="mt-0.5 text-sm font-semibold">
                  {liveStatus.current_location?.station_name || 'Between stations'}
                  {liveStatus.current_location?.station_code && ` (${liveStatus.current_location.station_code})`}
                </p>
                {liveStatus.current_location?.speed_kmh != null && (
                  <p className="mt-0.5 text-[11px] text-slate-300">
                    {Math.round(liveStatus.current_location.speed_kmh)} km/h
                  </p>
                )}
              </div>
              <div className="rounded-xl bg-white/10 p-3">
                <p className="text-[11px] text-slate-300">Next halt</p>
                <p className="mt-0.5 text-sm font-semibold">
                  {liveStatus.next_station?.name || 'Not reported'}
                  {liveStatus.next_station?.code && ` (${liveStatus.next_station.code})`}
                </p>
              </div>
            </div>
          </div>

          <PredictionInsightsCard
            prediction={liveStatus.prediction}
            delayRecovery={liveStatus.delay_recovery}
            observedAt={liveStatus.observed_at}
            servedFromCache={liveStatus.served_from_cache}
            source="LIVE"
          />

          <div className="mt-5 grid grid-cols-3 gap-1.5 sm:flex sm:flex-wrap sm:gap-2">
            <button type="button" onClick={() => setActiveTab('timeline')} className={tabClass('timeline')}>
              Route Timeline
            </button>
            <button type="button" onClick={() => setActiveTab('chart')} className={tabClass('chart')}>
              Delay Propagation
            </button>
            <button type="button" onClick={() => setActiveTab('map')} className={tabClass('map')}>
              Route Map
            </button>
          </div>

          <div className="mt-3">
            {activeTab === 'timeline' && (
              <div className="rounded-2xl border border-slate-200 bg-white p-3 sm:p-4">
                <RouteTimeline stations={liveStatus.delay_propagation} />
              </div>
            )}
            {activeTab === 'chart' && <DelayPropagationChart stations={liveStatus.delay_propagation} />}
            {activeTab === 'map' && (
              <RouteMap
                stations={liveStatus.delay_propagation}
                currentLocation={liveStatus.current_location}
              />
            )}
          </div>
        </section>
      )}
    </article>
  )
}

export default function TrainSearchPage() {
  const { authenticated } = useAuth()
  const [query, setQuery] = useState('')
  const [searchedQuery, setSearchedQuery] = useState('')
  const [results, setResults] = useState([])
  const [count, setCount] = useState(0)
  const [initialLiveStatus, setInitialLiveStatus] = useState(null)
  const [railradarNotice, setRailradarNotice] = useState('')
  const [recentSearches, setRecentSearches] = useState([])
  const [status, setStatus] = useState('idle')
  const [error, setError] = useState('')

  useEffect(() => {
    if (!authenticated) {
      setRecentSearches([])
      return
    }
    getRecentSearches().then(setRecentSearches).catch(() => {})
  }, [authenticated])

  async function runSearch(searchTerm) {
    const cleanQuery = searchTerm.trim()
    if (!cleanQuery) return

    setQuery(cleanQuery)
    setSearchedQuery(cleanQuery)
    setStatus('loading')
    setError('')
    setInitialLiveStatus(null)
    setRailradarNotice('')
    try {
      const data = await searchTrains(cleanQuery)
      setResults(data.results)
      setCount(data.count)
      setInitialLiveStatus(data.live_status ?? null)
      setRailradarNotice(data.railradar_notice ?? '')
      setStatus('success')
      if (authenticated) {
        getRecentSearches().then(setRecentSearches).catch(() => {})
      }
    } catch (requestError) {
      setResults([])
      setStatus('error')
      setError(
        requestError.response?.data?.detail ??
          'Could not reach the train search service. Check that the Django server is running.',
      )
    }
  }

  async function handleSearch(event) {
    event.preventDefault()
    await runSearch(query)
  }

  return (
    <div className="min-h-screen bg-[#f1f5f9] text-slate-900">
      <Navbar />

      <main className="mx-auto max-w-4xl px-4 py-7 sm:px-6 sm:py-10">
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-5 flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-[#071c49] text-orange-400">
              <TrainFront aria-hidden="true" className="h-6 w-6" />
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-orange-600">
                Spot your train
              </p>
              <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#071c49] sm:text-3xl">
                Live Train Status & Dynamic ETA
              </h1>
              <p className="mt-1.5 text-sm text-slate-600">
                Search by train number, name, route, or station code. Searching a 4–5 digit train number automatically imports it from RailRadar if missing.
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

          {recentSearches.length > 0 && (
            <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1 font-semibold text-slate-500">
                <History aria-hidden="true" className="h-3.5 w-3.5" /> Recent:
              </span>
              {recentSearches.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => runSearch(item.query)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 font-medium text-[#071c49] hover:border-orange-300 hover:bg-orange-50"
                >
                  {item.train_number || item.query}
                </button>
              ))}
            </div>
          )}
        </section>

        <section aria-live="polite" className="mt-6 space-y-4">
          {status === 'idle' && (
            <p className="px-1 text-sm text-slate-500">
              Enter a train number (e.g. <span className="font-mono">12951</span>) or station code to begin.
            </p>
          )}
          {status === 'error' && (
            <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              {error}
            </div>
          )}
          {status === 'success' && count === 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm leading-6 text-slate-600">
              <p className="font-semibold text-[#071c49]">No trains matched “{searchedQuery}”.</p>
              <p className="mt-1">
                Enter a 4–5 digit train number (like <span className="font-mono">12951</span>) to automatically fetch and save it from RailRadar, or search a train already in the database.
              </p>
              {railradarNotice && (
                <p className="mt-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  RailRadar: {railradarNotice}
                </p>
              )}
            </div>
          )}
          {status === 'success' && count > 0 && (
            <>
              <p className="px-1 text-sm text-slate-500">
                {count > results.length ? `Showing ${results.length} of ${count}` : `${count}`} result{count === 1 ? '' : 's'} for “{searchedQuery}”
              </p>
              {results.map((train) => (
                <TrainCard
                  key={train.id}
                  train={train}
                  initialLiveStatus={
                    initialLiveStatus?.train_number === train.train_number ? initialLiveStatus : null
                  }
                />
              ))}
            </>
          )}
        </section>
      </main>
    </div>
  )
}
