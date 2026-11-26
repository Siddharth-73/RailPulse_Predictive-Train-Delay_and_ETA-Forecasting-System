import { useState } from 'react'
import { ChevronDown, ChevronUp, TrainFront } from 'lucide-react'

function formatClock(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Asia/Kolkata',
  })
}

function StationRow({ station, isFirst, isLast, isIntermediate = false }) {
  const isCurrent = station.status === 'CURRENT'
  const isPassed = station.status === 'PASSED'
  const delay =
    station.actual_delay_min != null
      ? station.actual_delay_min
      : station.predicted_delay_min
  const isDelayed = delay != null && delay > 0

  return (
    <li
      className={`relative flex items-stretch gap-3 rounded-xl px-2 py-2 ${
        isCurrent ? 'bg-orange-50/90' : isIntermediate ? 'bg-slate-50/70' : ''
      }`}
    >
      <div className="w-14 shrink-0 text-right font-mono text-[11px] sm:w-16">
        <p className="text-slate-400">{formatClock(station.scheduled_arrival)}</p>
        {station.predicted_arrival ? (
          <p className="font-semibold text-orange-700">{formatClock(station.predicted_arrival)}</p>
        ) : (
          <p className={`font-semibold ${isCurrent ? 'text-[#071c49]' : 'text-slate-600'}`}>
            {isPassed || isCurrent ? formatClock(station.scheduled_arrival) : '—'}
          </p>
        )}
      </div>

      <div className="relative flex w-7 shrink-0 flex-col items-center">
        {!isFirst && (
          <span
            className={`absolute -top-2 h-4 w-0.5 ${
              isPassed || isCurrent ? 'bg-emerald-500' : 'bg-slate-200'
            }`}
          />
        )}
        {!isLast && (
          <span
            className={`absolute top-5 h-full w-0.5 ${
              isPassed ? 'bg-emerald-500' : 'bg-slate-200'
            }`}
          />
        )}
        {isCurrent ? (
          <span className="relative z-10 flex h-7 w-7 items-center justify-center rounded-full bg-orange-500 text-white shadow">
            <TrainFront aria-hidden="true" className="h-4 w-4" />
          </span>
        ) : (
          <span
            className={`relative z-10 mt-1 rounded-full border-2 ${
              isIntermediate ? 'h-2.5 w-2.5' : 'h-3.5 w-3.5'
            } ${
              isPassed
                ? 'border-emerald-500 bg-emerald-500'
                : 'border-slate-300 bg-white'
            }`}
          />
        )}
      </div>

      <div className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p
            className={`truncate ${
              isIntermediate ? 'text-xs font-medium text-slate-600' : 'text-sm font-semibold'
            } ${isCurrent ? 'text-orange-900' : 'text-[#071c49]'}`}
          >
            {station.station_name || station.station_code}
          </p>
          <p className="font-mono text-[11px] text-slate-500">
            {station.station_code} · Stop {station.sequence}
            {isCurrent && (
              <span className="ml-2 font-sans font-bold uppercase text-orange-700">Train here</span>
            )}
          </p>
        </div>

        {delay != null && (
          <span
            className={`rounded-full px-2.5 py-0.5 font-mono text-[11px] font-bold ${
              isDelayed ? 'bg-rose-50 text-rose-700' : 'bg-emerald-50 text-emerald-700'
            }`}
          >
            {delay > 0 ? `+${delay}m` : delay < 0 ? `${delay}m` : 'On time'}
            {station.actual_delay_min == null ? ' est.' : ''}
          </span>
        )}
      </div>
    </li>
  )
}

export default function RouteTimeline({ stations }) {
  const [expandedGroups, setExpandedGroups] = useState({})

  if (!stations || !stations.length) {
    return (
      <p className="rounded-xl bg-slate-50 p-4 text-xs text-slate-500">
        Station timeline is not available for this train yet.
      </p>
    )
  }

  // Group consecutive non-halt passing stations between halts (keeping first, last, and CURRENT).
  const sections = []
  let pendingPassing = []

  stations.forEach((station, idx) => {
    const isEndpoint = idx === 0 || idx === stations.length - 1
    const isVisibleStop = isEndpoint || station.status === 'CURRENT' || station.is_halt !== false

    if (isVisibleStop) {
      if (pendingPassing.length > 0 && sections.length > 0) {
        sections[sections.length - 1].intermediate = pendingPassing
        pendingPassing = []
      }
      sections.push({ station, intermediate: [] })
    } else {
      pendingPassing.push(station)
    }
  })

  const toggleGroup = (key) => {
    setExpandedGroups((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  return (
    <div className="max-h-[380px] overflow-y-auto pr-1 sm:max-h-[460px]">
      <ol className="space-y-0">
        {sections.map((section, secIdx) => {
          const groupKey = `${section.station.sequence}-${section.station.station_code}`
          const isExpanded = Boolean(expandedGroups[groupKey])
          const isFirst = secIdx === 0
          const isLastSection = secIdx === sections.length - 1

          return (
            <div key={groupKey}>
              <StationRow
                station={section.station}
                isFirst={isFirst}
                isLast={isLastSection && !section.intermediate.length}
              />

              {section.intermediate.length > 0 && (
                <>
                  <li className="relative flex items-center gap-3 px-2 py-1.5">
                    <div className="w-14 shrink-0 sm:w-16" />
                    <div className="relative flex w-7 shrink-0 justify-center">
                      <span
                        className={`h-6 w-0.5 ${
                          section.station.status === 'PASSED' ? 'bg-emerald-500' : 'bg-slate-200'
                        }`}
                      />
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleGroup(groupKey)}
                      className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-semibold text-slate-600 hover:border-orange-300 hover:bg-orange-50 hover:text-[#071c49]"
                    >
                      {isExpanded ? (
                        <>
                          <ChevronUp aria-hidden="true" className="h-3.5 w-3.5" />
                          Hide {section.intermediate.length} intermediate{' '}
                          {section.intermediate.length === 1 ? 'station' : 'stations'}
                        </>
                      ) : (
                        <>
                          <ChevronDown aria-hidden="true" className="h-3.5 w-3.5" />
                          {section.intermediate.length} intermediate{' '}
                          {section.intermediate.length === 1 ? 'station' : 'stations'}
                        </>
                      )}
                    </button>
                  </li>

                  {isExpanded &&
                    section.intermediate.map((sub) => (
                      <StationRow
                        key={`${sub.sequence}-${sub.station_code}`}
                        station={sub}
                        isFirst={false}
                        isLast={false}
                        isIntermediate
                      />
                    ))}
                </>
              )}
            </div>
          )
        })}
      </ol>
    </div>
  )
}
