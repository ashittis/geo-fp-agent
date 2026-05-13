import {
  BarChart, Bar, XAxis, YAxis, ReferenceLine, Tooltip, ResponsiveContainer, Cell
} from 'recharts'
import { FEATURE_LABELS } from '../../theme/tokens'

interface Props {
  shap: Record<string, number>
  featureVector?: number[]
}

const FEATURE_NAMES = [
  'distance_km', 'distance_norm', 'country_match', 'city_match', 'region_match',
  'diaspora_probability', 'ctrp_triggered', 'historical_fp_similarity',
  'address_similarity', 'border_proximity', 'metro_cluster_match',
]

export function ShapBarChart({ shap, featureVector }: Props) {
  const data = FEATURE_NAMES
    .map((name, i) => ({
      name,
      label: FEATURE_LABELS[name] || name,
      value: shap[name] ?? 0,
      rawValue: featureVector?.[i],
    }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))

  const maxAbs = Math.max(...data.map((d) => Math.abs(d.value)), 0.01)

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <span className="text-[11px] text-secondary uppercase tracking-wider font-semibold">SHAP Feature Contributions</span>
        <div className="flex gap-3 text-[10px]">
          <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-escalate inline-block" /> toward TRUE MATCH</span>
          <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-suppress inline-block" /> toward FALSE POSITIVE</span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart
          data={data}
          layout="vertical"
          margin={{ left: 8, right: 40, top: 4, bottom: 4 }}
        >
          <XAxis type="number" domain={[-maxAbs * 1.1, maxAbs * 1.1]} tick={{ fontSize: 10, fill: '#86868B' }} />
          <YAxis
            type="category"
            dataKey="label"
            width={120}
            tick={{ fontSize: 11, fill: '#1A1A1A' }}
          />
          <ReferenceLine x={0} stroke="#E5E5E5" strokeWidth={1.5} />
          <Tooltip
            formatter={(value: any, _: any, props: any) => [
              `${Number(value) > 0 ? '+' : ''}${Number(value).toFixed(4)}`,
              props.payload?.rawValue != null ? `Raw: ${Number(props.payload.rawValue).toFixed(4)}` : '',
            ]}
            labelFormatter={(label: any) => String(label)}
            contentStyle={{ fontSize: 11, border: '1px solid #E5E5E5', borderRadius: 8 }}
          />
          <Bar dataKey="value" radius={[0, 3, 3, 0]}>
            {data.map((entry) => (
              <Cell
                key={entry.name}
                fill={entry.value > 0 ? '#FF3B30' : '#30D158'}
                fillOpacity={0.8}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
