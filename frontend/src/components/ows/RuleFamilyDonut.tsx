import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts'
import { RULE_FAMILY_COLORS } from '../../theme/tokens'

interface Props {
  data: any[]
}

export function RuleFamilyDonut({ data }: Props) {
  const grouped: Record<string, number> = {}
  for (const item of data) {
    const fam = item.rule_family || 'UNKNOWN'
    grouped[fam] = (grouped[fam] || 0) + item.count
  }

  const chartData = Object.entries(grouped).map(([family, count]) => ({ family, count }))
  const total = chartData.reduce((s, d) => s + d.count, 0)

  return (
    <div className="relative">
      <ResponsiveContainer width="100%" height={180}>
        <PieChart>
          <Pie
            data={chartData}
            dataKey="count"
            nameKey="family"
            cx="50%"
            cy="50%"
            innerRadius={52}
            outerRadius={78}
            paddingAngle={2}
          >
            {chartData.map((entry) => (
              <Cell key={entry.family} fill={RULE_FAMILY_COLORS[entry.family] || '#86868B'} />
            ))}
          </Pie>
          <Tooltip
            formatter={(v: any) => [`${v} alerts (${Math.round((Number(v) / total) * 100)}%)`]}
            contentStyle={{ fontSize: 12, border: '1px solid #E5E5E5', borderRadius: 8 }}
          />
        </PieChart>
      </ResponsiveContainer>
      {/* Center label */}
      <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
        <div className="text-[24px] font-semibold leading-none">{total}</div>
        <div className="text-[11px] text-secondary mt-1">Total</div>
      </div>
      {/* Legend */}
      <div className="flex justify-center gap-4 mt-1">
        {chartData.map((d) => (
          <div key={d.family} className="flex items-center gap-1.5 text-[11px]">
            <span className="w-2.5 h-2.5 rounded-full" style={{ background: RULE_FAMILY_COLORS[d.family] || '#86868B' }} />
            <span className="text-secondary">{d.family}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
