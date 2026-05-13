import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { RULE_FAMILY_COLORS } from '../../theme/tokens'
import { useRuleDistribution } from '../../hooks/useStats'
import { LoadingSpinner } from '../shared/LoadingSpinner'

export function RuleDistributionChart() {
  const { data, isLoading } = useRuleDistribution()

  if (isLoading) return <div className="flex justify-center py-8"><LoadingSpinner /></div>
  if (!data || data.length === 0) return <div className="text-secondary text-sm py-4">No rule data yet</div>

  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} layout="vertical" margin={{ left: 16, right: 32, top: 4, bottom: 4 }}>
        <XAxis type="number" tick={{ fontSize: 11, fill: '#86868B' }} />
        <YAxis
          type="category"
          dataKey="rule_code"
          tick={{ fontSize: 11, fill: '#1A1A1A', fontFamily: 'DM Mono, monospace' }}
          width={54}
        />
        <Tooltip
          formatter={(value: any, _: any, props: any) => [
            `${value} alerts`,
            props.payload?.description || props.payload?.rule_code,
          ]}
          contentStyle={{ fontSize: 12, border: '1px solid #E5E5E5', borderRadius: 8 }}
        />
        <Bar dataKey="count" radius={[0, 4, 4, 0]}>
          {data.map((entry: any) => (
            <Cell
              key={entry.rule_code}
              fill={RULE_FAMILY_COLORS[entry.rule_family] || '#86868B'}
              fillOpacity={0.85}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
