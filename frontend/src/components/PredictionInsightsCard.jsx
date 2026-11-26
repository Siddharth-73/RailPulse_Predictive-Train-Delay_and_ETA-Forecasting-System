import { Clock3, Gauge, TrendingDown, TrendingUp } from 'lucide-react'

function formatTimeIST(isoValue) {
  if (!isoValue) return null
  const date = new Date(isoValue)
  if (Number.isNaN(date.getTime())) return null
  return date.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Asia/Kolkata',
  })
}

function formatDelayLabel(minutes) {
  if (minutes > 0) return `${minutes} min late`
  if (minutes < 0) return `${Math.abs(minutes)} min early`
  return 'On time'
}

export default function PredictionInsightsCard({
  prediction,
  delayRecovery,
  observedAt,
  servedFromCache,
  source = 'LIVE',
}) {
  if (!prediction?.available) {
    return (
      <p className="mt-3 text-xs text-slate-500">
        A next-station ETA prediction is unavailable for this observation.
      </p>
    )
  }

  const ci = prediction.confidence_interval
  const predictedTime = formatTimeIST(prediction.predicted_arrival_time)
  const earliestTime = formatTimeIST(prediction.eta_range?.earliest)
  const latestTime = formatTimeIST(prediction.eta_range?.latest)

  return (
    <div className="mt-4 space-y-3">
      <div className="rounded-xl border border-orange-200 bg-orange-50/80 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-orange-800">
              Next-station ETA forecast
              {prediction.next_station_code ? ` · ${prediction.next_station_code}` : ''}
            </p>
            <div className="mt-1 flex flex-wrap items-baseline gap-2">
              {predictedTime && (
                <span className="font-mono text-xl font-bold text-[#071c49]">{predictedTime}</span>
              )}
              <span className="text-sm font-bold text-[#071c49]">
                ({formatDelayLabel(prediction.predicted_arrival_delay_min)})
              </span>
            </div>
          </div>
          <span className="rounded-full bg-white px-2.5 py-1 font-mono text-[11px] font-medium text-slate-600">
            {prediction.model_version}
          </span>
        </div>

        {ci && (
          <div className="mt-3 rounded-lg bg-white/90 px-3 py-2 text-xs text-slate-700">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#071c49]">
                <Gauge aria-hidden="true" className="h-3.5 w-3.5 text-orange-600" />
                Uncertainty range ({Math.round(ci.coverage_target * 100)}% conformal):
              </span>
              <span className="font-mono font-semibold text-[#071c49]">
                {earliestTime && latestTime
                  ? `${earliestTime}–${latestTime}`
                  : `${ci.lower_delay_min} to ${ci.upper_delay_min} min`}
              </span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Interval ±{ci.half_width_min} min calibrated via split conformal prediction
              {ci.holdout_empirical_coverage != null
                ? ` (${(ci.holdout_empirical_coverage * 100).toFixed(1)}% empirical coverage on unseen holdout).`
                : '.'}
            </p>
          </div>
        )}
      </div>

      {delayRecovery && (
        <div className="rounded-xl border border-slate-200 bg-white p-3.5">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Delay recovery intelligence
          </p>
          <p className="mt-1 flex items-center gap-1.5 text-sm font-bold text-[#071c49]">
            {delayRecovery.direction === 'recovery' ? (
              <>
                <TrendingDown aria-hidden="true" className="h-4 w-4 text-emerald-600" />
                Expected to recover {delayRecovery.minutes} min
              </>
            ) : delayRecovery.direction === 'additional_delay' ? (
              <>
                <TrendingUp aria-hidden="true" className="h-4 w-4 text-rose-600" />
                Expected to accumulate {Math.abs(delayRecovery.minutes)} min additional delay
              </>
            ) : (
              'Expected delay to remain similar'
            )}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Computed as Current Delay − Predicted Delay. This is a statistical estimate, not a guarantee.
          </p>
        </div>
      )}

      {source === 'LIVE' && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <Clock3 aria-hidden="true" className="h-3.5 w-3.5 text-slate-500" />
            Data freshness: {observedAt ? new Date(observedAt).toLocaleString() : 'timestamp unavailable'}
          </span>
          <span className="font-medium">
            {servedFromCache ? 'Cached (2-min window)' : 'Freshly fetched'}
          </span>
        </div>
      )}
    </div>
  )
}
