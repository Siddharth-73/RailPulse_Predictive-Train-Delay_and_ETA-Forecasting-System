import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const row = payload[0].payload
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-md">
      <p className="font-bold text-[#071c49]">
        {row.station_name || row.station_code} ({row.station_code})
      </p>
      <p className="mt-0.5 text-[11px] uppercase tracking-wide text-slate-500">{row.status}</p>
      {row.actual_delay_min != null && (
        <p className="mt-1 font-semibold text-emerald-700">
          Observed delay: {row.actual_delay_min} min
        </p>
      )}
      {row.predicted_delay_min != null && (
        <p className="mt-1 font-semibold text-orange-700">
          Predicted delay: {row.predicted_delay_min} min
        </p>
      )}
      {row.lower_delay_min != null && row.upper_delay_min != null && (
        <p className="mt-0.5 text-slate-600">
          80% range: {row.lower_delay_min} to {row.upper_delay_min} min
        </p>
      )}
    </div>
  )
}

export default function DelayPropagationChart({ stations }) {
  if (!stations || stations.length < 2) return null

  const chartData = stations.map((stop) => ({
    ...stop,
    ci_range:
      stop.lower_delay_min != null && stop.upper_delay_min != null
        ? [stop.lower_delay_min, stop.upper_delay_min]
        : null,
  }))

  const hasAnyValues = chartData.some(
    (row) => row.actual_delay_min != null || row.predicted_delay_min != null,
  )
  if (!hasAnyValues) return null

  return (
    <section className="mt-4 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-[#071c49]">Delay propagation across route</h3>
          <p className="text-xs text-slate-500">
            Observed delays (solid green) vs. model-propagated predictions (dashed orange). The conformal range applies to the next stop forecast only.
          </p>
        </div>
      </div>

      <div className="mt-4 h-52 w-full sm:h-64">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={chartData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="station_code" tick={{ fontSize: 11, fill: '#475569' }} />
            <YAxis
              tick={{ fontSize: 11, fill: '#475569' }}
              unit="m"
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Area
              type="monotone"
              dataKey="ci_range"
              name="Conformal interval"
              stroke="none"
              fill="#fed7aa"
              fillOpacity={0.55}
              connectNulls
            />
            <Line
              type="monotone"
              dataKey="actual_delay_min"
              name="Observed delay"
              stroke="#059669"
              strokeWidth={2.5}
              dot={{ r: 3.5, fill: '#059669' }}
              connectNulls={false}
            />
            <Line
              type="monotone"
              dataKey="predicted_delay_min"
              name="Predicted delay"
              stroke="#ea580c"
              strokeWidth={2.5}
              strokeDasharray="5 5"
              dot={{ r: 3.5, fill: '#ea580c' }}
              connectNulls
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
