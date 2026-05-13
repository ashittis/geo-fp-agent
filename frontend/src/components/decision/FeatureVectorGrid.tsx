import { FEATURE_LABELS } from '../../theme/tokens'

interface Props {
  featureVector: number[]
  shap?: Record<string, number>
}

const FEATURE_NAMES = [
  'distance_km', 'distance_norm', 'country_match', 'city_match', 'region_match',
  'diaspora_probability', 'ctrp_triggered', 'historical_fp_similarity',
  'address_similarity', 'border_proximity', 'metro_cluster_match',
  'street_similarity', 'postal_match',
]

const DISTANCE_CATEGORIES = [
  { max: 50, label: 'SAME CITY', color: '#30D158' },
  { max: 300, label: 'SAME REGION', color: '#34C759' },
  { max: 800, label: 'SAME COUNTRY', color: '#FF9F0A' },
  { max: Infinity, label: 'CROSS BORDER', color: '#FF3B30' },
]

function getDistanceCategory(km: number) {
  return DISTANCE_CATEGORIES.find((c) => km <= c.max) || DISTANCE_CATEGORIES[3]
}

function ProgressBar({ value, color }: { value: number; color: string }) {
  return (
    <div className="w-full h-1.5 bg-[#E5E5E5] rounded-full mt-1 overflow-hidden">
      <div
        className="h-full rounded-full transition-all"
        style={{ width: `${Math.min(100, value * 100)}%`, background: color }}
      />
    </div>
  )
}

function YesNoPill({ value }: { value: number }) {
  return (
    <span
      className="text-[10px] font-semibold px-2 py-0.5 rounded-full"
      style={{
        color: value ? '#30D158' : '#86868B',
        background: value ? '#E8F9EC' : '#F5F5F7',
      }}
    >
      {value ? 'YES' : 'NO'}
    </span>
  )
}

export function FeatureVectorGrid({ featureVector, shap }: Props) {
  return (
    <div className="grid grid-cols-4 gap-3">
      {FEATURE_NAMES.map((name, i) => {
        const val = featureVector[i] ?? 0
        const shapVal = shap?.[name]
        const tileColor = shapVal != null
          ? shapVal > 0.05 ? '#FFF5F5' : shapVal < -0.05 ? '#F0FFF4' : '#FAFAFA'
          : '#FAFAFA'

        let display: React.ReactNode
        if (name === 'distance_km') {
          const cat = getDistanceCategory(val)
          display = (
            <>
              <div className="text-[20px] font-semibold leading-none mt-1">{val.toFixed(0)}<span className="text-[11px] font-normal ml-1 text-secondary">km</span></div>
              <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded mt-1 inline-block" style={{ color: cat.color, background: `${cat.color}20` }}>{cat.label}</span>
            </>
          )
        } else if (name === 'ctrp_triggered') {
          display = (
            <>
              <div className="text-[20px] font-semibold leading-none mt-1">{val ? '1' : '0'}</div>
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full mt-1 inline-block"
                style={{ color: val ? '#FF3B30' : '#86868B', background: val ? '#FFEBE9' : '#F5F5F7' }}>
                {val ? 'CTRP HIT' : 'CLEAR'}
              </span>
            </>
          )
        } else if (['country_match', 'city_match', 'region_match', 'border_proximity', 'metro_cluster_match', 'postal_match'].includes(name)) {
          display = (
            <>
              <div className="text-[20px] font-semibold leading-none mt-1">{val ? '1' : '0'}</div>
              <div className="mt-1"><YesNoPill value={val} /></div>
            </>
          )
        } else {
          // Continuous 0-1
          const pct = name === 'distance_norm' ? val : Math.min(1, val)
          display = (
            <>
              <div className="text-[20px] font-semibold leading-none mt-1">
                {(pct * 100).toFixed(0)}<span className="text-[11px] font-normal ml-0.5 text-secondary">%</span>
              </div>
              <ProgressBar value={pct} color={shapVal != null && shapVal < 0 ? '#30D158' : '#0066CC'} />
            </>
          )
        }

        return (
          <div
            key={name}
            className="rounded-card p-3 flex flex-col"
            style={{ background: tileColor, border: '1px solid #E5E5E5' }}
          >
            <div className="text-[9px] font-semibold uppercase tracking-wider text-secondary">{FEATURE_LABELS[name]}</div>
            {display}
          </div>
        )
      })}
    </div>
  )
}
