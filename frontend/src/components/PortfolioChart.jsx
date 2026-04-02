import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-dk-surface border border-dk-border rounded px-3 py-2 text-sm"
         style={{ animation: 'tooltip-fade-in 100ms ease' }}>
      <p className="text-dk-muted mb-0.5 text-xs">{label}</p>
      <p className="font-mono font-medium text-dk-text">
        ${Number(payload[0].value).toLocaleString('en-US', { minimumFractionDigits: 2 })}
      </p>
    </div>
  )
}

export default function PortfolioChart({ data }) {
  if (!data?.length) {
    return (
      <div className="flex items-center justify-center h-48 text-sm text-dk-dim">
        No trade history yet — chart will appear after the first trade.
      </div>
    )
  }

  const formatted = data.map((d) => ({
    ...d,
    label: new Date(d.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
  }))

  const first = formatted[0]?.value ?? 0
  const last = formatted[formatted.length - 1]?.value ?? 0
  const lineColor = last >= first ? '#00C853' : '#FF1744'

  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={formatted} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#21262D" vertical={false} />
        <XAxis
          dataKey="label"
          tick={{ fontSize: 11, fill: '#6E7681', fontFamily: 'JetBrains Mono, monospace' }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          tick={{ fontSize: 11, fill: '#6E7681', fontFamily: 'JetBrains Mono, monospace' }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
          width={44}
        />
        <Tooltip
          content={<CustomTooltip />}
          wrapperStyle={{ transition: 'none', animation: 'tooltip-fade-in 100ms ease' }}
        />
        <Line
          type="monotone"
          dataKey="value"
          stroke={lineColor}
          strokeWidth={2}
          dot={false}
          activeDot={{ r: 4, strokeWidth: 0, fill: lineColor }}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  )
}
