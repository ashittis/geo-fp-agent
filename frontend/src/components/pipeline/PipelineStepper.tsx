import { useState } from 'react'
import { FEATURE_NAMES, FEATURE_LABELS } from '../../theme/tokens'

interface Props {
  alert: any
}

function NodeHeader({
  nodeId, title, expanded, onToggle
}: {
  nodeId: string
  title: string
  expanded: boolean
  onToggle: () => void
}) {
  return (
    <button
      className="w-full flex items-center gap-3 py-3 px-4 hover:bg-surface transition-colors text-left"
      onClick={onToggle}
    >
      <span className="text-[11px] font-mono font-semibold bg-[#1A1A1A] text-white px-1.5 py-0.5 rounded shrink-0">{nodeId}</span>
      <span className="font-medium text-[14px] flex-1">{title}</span>
      <svg
        width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5"
        className={`transition-transform shrink-0 ${expanded ? 'rotate-180' : ''}`}
      >
        <polyline points="4,6 8,10 12,6" />
      </svg>
    </button>
  )
}

export function PipelineStepper({ alert }: Props) {
  const fv = alert.feature_vector || []
  const ps = alert.pipeline_summary || {}
  // shap available via parent XGBoostPanel — not used in stepper directly
  const caseData = alert.case || {}
  const prob = caseData.risk_score ?? 0

  const [expanded, setExpanded] = useState<Record<string, boolean>>({
    n02: true, n03: true, n04: true, n05: true,
    n06: false, n07: true, n08: true, n09: true,
  })

  const toggle = (id: string) => setExpanded((e) => ({ ...e, [id]: !e[id] }))

  const customer = alert.customer || {}
  const watchlist = alert.watchlist || {}

  // Determine distance category from feature vector
  const distKm = fv[0] ?? 0
  const distCat = distKm <= 50 ? 'SAME CITY' : distKm <= 300 ? 'SAME REGION' : distKm <= 800 ? 'SAME COUNTRY' : 'CROSS BORDER'
  const distColor = distKm <= 50 ? '#30D158' : distKm <= 300 ? '#34C759' : distKm <= 800 ? '#FF9F0A' : '#FF3B30'

  const decisionThreshold = prob < 0.30 ? 'SUPPRESS' : prob <= 0.60 ? 'REVIEW' : 'ESCALATE'
  const decisionColor = prob < 0.30 ? '#30D158' : prob <= 0.60 ? '#FF9F0A' : '#FF3B30'

  return (
    <div className="border border-border rounded-card overflow-hidden divide-y divide-border">

      {/* N-02 */}
      <div>
        <NodeHeader nodeId="N-02" title="Address Normalisation" expanded={expanded.n02} onToggle={() => toggle('n02')} />
        {expanded.n02 && (
          <div className="px-4 pb-4 grid grid-cols-2 gap-4">
            {[
              { label: 'Customer', city: ps.customer_city || customer.city, country: ps.customer_country || customer.country, raw: `${customer.city}, ${customer.country}` },
              { label: 'Watchlist', city: ps.watchlist_city || watchlist.city, country: ps.watchlist_country || watchlist.country, raw: `${watchlist.city}, ${watchlist.country}` },
            ].map(({ label, city, country, raw }) => (
              <div key={label} className="bg-surface rounded-card p-3">
                <div className="text-[11px] text-secondary mb-2 font-medium">{label}</div>
                <div className="text-[12px] text-secondary line-through mb-1">{raw}</div>
                <div className="text-[13px] font-medium">city: {city}</div>
                <div className="text-[13px] font-medium">country: <span className="font-mono">{country}</span></div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* N-03 */}
      <div>
        <NodeHeader nodeId="N-03" title="Geocoding" expanded={expanded.n03} onToggle={() => toggle('n03')} />
        {expanded.n03 && (
          <div className="px-4 pb-4 grid grid-cols-2 gap-4">
            {[
              { label: 'Customer', lat: customer.lat, lon: customer.lon, city: customer.city, country: customer.country },
              { label: 'Watchlist', lat: watchlist.lat, lon: watchlist.lon, city: watchlist.city, country: watchlist.country },
            ].map(({ label, lat, lon, city, country }) => (
              <div key={label} className="bg-surface rounded-card p-3">
                <div className="text-[11px] text-secondary mb-2 font-medium">{label}</div>
                <div className="text-[13px]">{city}, {country}</div>
                {lat != null ? (
                  <div className="font-mono text-[12px] text-secondary mt-1">
                    {lat.toFixed(4)}°N, {lon?.toFixed(4)}°E
                  </div>
                ) : (
                  <div className="text-[12px] text-review mt-1">Coordinates not found</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* N-04 */}
      <div>
        <NodeHeader nodeId="N-04" title="Distance Calculation" expanded={expanded.n04} onToggle={() => toggle('n04')} />
        {expanded.n04 && (
          <div className="px-4 pb-4 flex items-center gap-6">
            <div>
              <div className="text-[36px] font-bold leading-none">{distKm.toFixed(1)}<span className="text-[16px] font-normal ml-1 text-secondary">km</span></div>
            </div>
            <span className="text-[13px] font-semibold px-3 py-1 rounded-full" style={{ color: distColor, background: `${distColor}18` }}>
              {distCat}
            </span>
            <div className="text-[12px] text-secondary">
              norm: <span className="font-mono">{(fv[1] ?? 0).toFixed(4)}</span>
            </div>
          </div>
        )}
      </div>

      {/* N-05 */}
      <div>
        <NodeHeader nodeId="N-05" title="Geo Rules (10 signals)" expanded={expanded.n05} onToggle={() => toggle('n05')} />
        {expanded.n05 && (
          <div className="px-4 pb-4">
            <div className="grid grid-cols-2 gap-2">
              {[
                { name: 'country_match', val: fv[2] },
                { name: 'city_match', val: fv[3] },
                { name: 'region_match', val: fv[4] },
                { name: 'diaspora_probability', val: fv[5], pct: true },
                { name: 'ctrp_triggered', val: fv[6], danger: true },
                { name: 'historical_fp_similarity', val: fv[7], pct: true },
                { name: 'address_similarity', val: fv[8], pct: true },
                { name: 'border_proximity', val: fv[9] },
                { name: 'metro_cluster_match', val: fv[10] },
                { name: 'street_similarity', val: fv[11], pct: true },
                { name: 'postal_match', val: fv[12] },
              ].map(({ name, val, pct, danger }) => (
                <div key={name} className="flex items-center justify-between bg-surface rounded px-3 py-2">
                  <span className="text-[12px] text-secondary">{FEATURE_LABELS[name] || name}</span>
                  {pct ? (
                    <span className="text-[12px] font-semibold font-mono">{((val ?? 0) * 100).toFixed(1)}%</span>
                  ) : (
                    <span
                      className="text-[11px] font-semibold px-2 py-0.5 rounded-full"
                      style={{
                        color: val ? (danger ? '#FF3B30' : '#30D158') : '#86868B',
                        background: val ? (danger ? '#FFEBE9' : '#E8F9EC') : '#F5F5F7',
                      }}
                    >
                      {val ? 'YES' : 'NO'}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* N-06 */}
      <div>
        <NodeHeader nodeId="N-06" title="Feature Vector Assembly (13D)" expanded={expanded.n06} onToggle={() => toggle('n06')} />
        {expanded.n06 && fv.length > 0 && (
          <div className="px-4 pb-4">
            <div className="font-mono text-[12px] bg-surface rounded-card p-3 leading-relaxed">
              {FEATURE_NAMES.map((name, i) => (
                <div key={name} className="flex items-center gap-3">
                  <span className="w-[200px] shrink-0 text-secondary">{name}</span>
                  <span className="font-semibold">{(fv[i] ?? 0).toFixed(4)}</span>
                  {name === 'historical_fp_similarity' && (
                    <span className="text-[10px] text-secondary ml-2">← updated by N-07</span>
                  )}
                </div>
              ))}
            </div>
            <div className="mt-2 text-[12px] text-secondary">
              Address similarity = TF-IDF × 0.7 + Levenshtein × 0.3 = <span className="font-mono font-medium">{((fv[8] ?? 0) * 100).toFixed(1)}%</span>
            </div>
          </div>
        )}
      </div>

      {/* N-07 */}
      <div>
        <NodeHeader nodeId="N-07" title="Historical Case Memory (k-NN)" expanded={expanded.n07} onToggle={() => toggle('n07')} />
        {expanded.n07 && (
          <div className="px-4 pb-4">
            <div className="grid grid-cols-3 gap-3">
              <div className="bg-surface rounded-card p-3 text-center">
                <div className="text-[24px] font-semibold">{((fv[7] ?? 0) * 100).toFixed(0)}%</div>
                <div className="text-[11px] text-secondary">Historical FP Similarity</div>
              </div>
              <div className="bg-surface rounded-card p-3 text-center">
                <div className="text-[24px] font-semibold">k=20</div>
                <div className="text-[11px] text-secondary">Neighbours</div>
              </div>
              <div className="bg-surface rounded-card p-3 text-center">
                <div className="text-[24px] font-semibold">60/40</div>
                <div className="text-[11px] text-secondary">Vector/Pair Weight</div>
              </div>
            </div>
            <div className="text-[12px] text-secondary mt-3">
              Dual strategy: kNN vector similarity (60%) + exact city-pair matching (40%).
              High similarity → similar past cases were false positives → pushes toward SUPPRESS.
            </div>
          </div>
        )}
      </div>

      {/* N-08 — XGBoost is shown in the parent page via XGBoostPanel */}
      <div>
        <NodeHeader nodeId="N-08" title="XGBoost Prediction" expanded={expanded.n08} onToggle={() => toggle('n08')} />
        {expanded.n08 && (
          <div className="px-4 pb-4 flex items-center gap-4">
            <div className="text-[12px] text-secondary font-mono">[13D vector]</div>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <line x1="5" y1="12" x2="19" y2="12" /><polyline points="15,8 19,12 15,16" />
            </svg>
            <div className="bg-surface rounded-card px-3 py-2 text-[12px] text-secondary">XGBoost (200 estimators, depth 6)</div>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <line x1="5" y1="12" x2="19" y2="12" /><polyline points="15,8 19,12 15,16" />
            </svg>
            <div className="text-[28px] font-bold font-mono" style={{ color: prob < 0.30 ? '#30D158' : prob <= 0.60 ? '#FF9F0A' : '#FF3B30' }}>
              {prob.toFixed(4)}
            </div>
          </div>
        )}
      </div>

      {/* N-09 */}
      <div>
        <NodeHeader nodeId="N-09" title="Decision Engine" expanded={expanded.n09} onToggle={() => toggle('n09')} />
        {expanded.n09 && (
          <div className="px-4 pb-4">
            {/* Threshold band */}
            <div className="relative h-8 rounded-full overflow-hidden flex mb-3">
              <div className="flex-[0.30] bg-[#30D158] flex items-center justify-center text-white text-[10px] font-semibold">
                &lt; 0.30 SUPPRESS
              </div>
              <div className="flex-[0.30] bg-[#FF9F0A] flex items-center justify-center text-white text-[10px] font-semibold">
                0.30–0.60 REVIEW
              </div>
              <div className="flex-[0.40] bg-[#FF3B30] flex items-center justify-center text-white text-[10px] font-semibold">
                &gt; 0.60 ESCALATE
              </div>
              {/* Probability marker */}
              <div
                className="absolute top-0 bottom-0 w-1 bg-[#1A1A1A]"
                style={{ left: `${Math.min(99, prob * 100)}%` }}
              />
            </div>
            <div className="text-[12px] text-secondary">
              Probability <span className="font-mono font-semibold text-primary">{prob.toFixed(4)}</span>
              {' '}→ falls in <span className="font-semibold" style={{ color: decisionColor }}>{decisionThreshold}</span> zone
            </div>
          </div>
        )}
      </div>

    </div>
  )
}
