import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useReviews, useLabelCase } from '../hooks/useReviews'
import { LoadingSpinner } from '../components/shared/LoadingSpinner'
import { SectionHeader } from '../components/shared/SectionHeader'
import { StatusBadge } from '../components/shared/StatusBadge'
import { RuleCodeBadge } from '../components/shared/RuleCodeBadge'
import { useStats } from '../hooks/useStats'
import { COLORS } from '../theme/tokens'
import { api } from '../api/client'

function RiskScoreBar({ score }: { score: number }) {
  const pct = Math.min(100, ((score - 0.30) / 0.30) * 100)
  return (
    <div className="mt-2">
      <div className="flex justify-between text-[10px] text-secondary mb-0.5">
        <span>0.30</span>
        <span className="font-mono font-semibold" style={{ color: COLORS.review }}>{score.toFixed(4)}</span>
        <span>0.60</span>
      </div>
      <div className="w-full h-1.5 bg-[#E5E5E5] rounded-full overflow-hidden">
        <div
          className="h-full rounded-full"
          style={{ width: `${pct}%`, background: COLORS.review }}
        />
      </div>
    </div>
  )
}

export function ReviewsPage() {
  const navigate = useNavigate()
  const { data, isLoading } = useReviews()
  const { data: statsData } = useStats()
  const { mutate: labelCase, isPending } = useLabelCase()
  const [selected, setSelected] = useState<string | null>(null)
  const [labelled, setLabelled] = useState<Record<string, number>>({})

  const { data: recentAlerts = [] } = useQuery({
    queryKey: ['alerts', { limit: 5 }],
    queryFn: () => api.alerts({ limit: 5 }),
    select: (d: any) => d.items ?? [],
    staleTime: 30_000,
  })

  const items = data?.items ?? []
  const reviewStats = statsData?.review || {}

  const selectedCase = items.find((c: any) => c.case_id === selected)

  const handleLabel = (caseId: string, label: number) => {
    labelCase({ caseId, label })
    setLabelled((prev) => ({ ...prev, [caseId]: label }))
  }

  return (
    <div className="p-6">
      <SectionHeader title="Reviews" subtitle="UNCERTAIN cases awaiting analyst labelling" />

      {/* Stats strip */}
      <div className="flex gap-3 mb-6">
        {[
          { label: 'Pending', value: reviewStats.pending_reviews ?? items.length, color: COLORS.review },
          { label: 'Labelled FP', value: reviewStats.labelled_fp ?? 0, color: COLORS.suppress },
          { label: 'Labelled TP', value: reviewStats.labelled_tp ?? 0, color: COLORS.escalate },
          { label: 'Total Cases', value: reviewStats.total_cases ?? 0 },
        ].map(({ label, value, color }) => (
          <div key={label} className="bg-surface rounded-card px-4 py-3 min-w-[120px]">
            <div className="text-[28px] font-semibold leading-none" style={{ color: color || '#1A1A1A' }}>{value}</div>
            <div className="text-[11px] text-secondary mt-1">{label}</div>
          </div>
        ))}
      </div>

      {isLoading && <div className="flex justify-center py-12"><LoadingSpinner /></div>}

      {!isLoading && items.length === 0 && (
        <div>
          <div className="flex items-center gap-3 mb-6 text-secondary">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#30D158" strokeWidth="2">
              <polyline points="20,6 9,17 4,12" />
            </svg>
            <span className="text-[13px]">No pending reviews — all UNCERTAIN cases have been labelled.</span>
          </div>

          {recentAlerts.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="text-[13px] font-semibold">Recent Cases</div>
                <button
                  className="text-[12px] text-info hover:underline"
                  onClick={() => navigate('/alerts')}
                >
                  View all in Alerts →
                </button>
              </div>
              <div className="grid grid-cols-5 gap-3">
                {recentAlerts.slice(0, 5).map((a: any) => (
                  <div
                    key={a.alert_id}
                    className="border border-border rounded-card p-3 cursor-pointer hover:bg-surface hover:shadow-sm transition-all"
                    onClick={() => navigate(`/alerts/${a.alert_id}`)}
                  >
                    <div className="text-[13px] font-medium truncate mb-1">{a.customer_name || 'Customer'}</div>
                    <div className="text-[11px] text-secondary truncate mb-2">
                      {a.customer_city} → {a.watchlist_city || '—'}
                    </div>
                    <div className="flex flex-wrap gap-1 mb-2">
                      {a.rule_code && <RuleCodeBadge ruleCode={a.rule_code} ruleFamily={a.rule_family} />}
                    </div>
                    <div className="flex items-center justify-between">
                      <StatusBadge status={a.status} />
                      <span className="text-[11px] font-mono text-secondary">
                        {(a.risk_score ?? 0).toFixed(4)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {!isLoading && items.length > 0 && (
        <div className="grid grid-cols-5 gap-4">
          {/* Case list */}
          <div className="col-span-2 flex flex-col gap-2 overflow-y-auto max-h-[calc(100vh-280px)]">
            {items.map((c: any) => {
              const isLabelled = labelled[c.case_id] != null
              const isSelected = selected === c.case_id

              return (
                <div
                  key={c.case_id}
                  className={`border rounded-card p-3 cursor-pointer transition-colors ${isSelected ? 'border-info bg-[#E5F0FF]' : 'border-border hover:bg-surface'} ${isLabelled ? 'opacity-50' : ''}`}
                  onClick={() => setSelected(c.case_id)}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="text-[13px] font-medium">{c.customer_name || 'Customer'}</div>
                    {isLabelled && (
                      <span
                        className="text-[10px] font-semibold px-1.5 py-0.5 rounded"
                        style={{
                          color: labelled[c.case_id] === 0 ? COLORS.suppress : COLORS.escalate,
                          background: labelled[c.case_id] === 0 ? '#E8F9EC' : '#FFEBE9',
                        }}
                      >
                        {labelled[c.case_id] === 0 ? 'FP' : 'TP'}
                      </span>
                    )}
                  </div>
                  <div className="text-[12px] text-secondary mt-0.5">
                    {c.customer_city}, {c.customer_country}
                    <span className="mx-1">→</span>
                    {c.watchlist_city}, {c.watchlist_country}
                  </div>
                  {c.watchlist_name && (
                    <div className="text-[11px] text-secondary mt-0.5">vs {c.watchlist_name}</div>
                  )}
                  <RiskScoreBar score={c.risk_score ?? 0.45} />
                </div>
              )
            })}
          </div>

          {/* Case detail */}
          <div className="col-span-3">
            {!selectedCase ? (
              <div className="flex items-center justify-center h-full text-secondary text-sm">
                Select a case to review
              </div>
            ) : (
              <div className="border border-border rounded-card p-5 flex flex-col gap-5">
                <div>
                  <div className="text-[11px] text-secondary uppercase tracking-wider mb-2">Case</div>
                  <div className="font-semibold text-[18px]">{selectedCase.customer_name}</div>
                  <div className="text-secondary text-sm mt-1">
                    {selectedCase.customer_city}, {selectedCase.customer_country}
                    {' '}→ Watchlist: {selectedCase.watchlist_city}, {selectedCase.watchlist_country}
                  </div>
                </div>

                <div>
                  <div className="text-[11px] text-secondary uppercase tracking-wider mb-2">Risk Score</div>
                  <div className="text-[32px] font-bold font-mono" style={{ color: COLORS.review }}>
                    {(selectedCase.risk_score ?? 0).toFixed(4)}
                  </div>
                  <div className="text-[12px] text-secondary mt-1">
                    Falls in REVIEW zone (0.30–0.60). Analyst decision required.
                  </div>
                </div>

                <div className="text-[12px] bg-[#FFF4E5] border border-[#FF9F0A40] rounded-card p-3 text-[#8A5200]">
                  This case was automatically flagged for review because the XGBoost model assigned a
                  probability between the suppress (0.30) and escalate (0.60) thresholds.
                  Your label will be used to train future model versions.
                </div>

                {labelled[selectedCase.case_id] != null ? (
                  <div
                    className="py-4 rounded-card text-center font-semibold text-white text-[15px]"
                    style={{ background: labelled[selectedCase.case_id] === 0 ? COLORS.suppress : COLORS.escalate }}
                  >
                    Labelled as {labelled[selectedCase.case_id] === 0 ? 'FALSE POSITIVE' : 'TRUE POSITIVE'}
                  </div>
                ) : (
                  <div className="flex gap-3">
                    <button
                      className="flex-1 py-4 rounded-card font-semibold text-white text-[15px] disabled:opacity-50 transition-opacity"
                      style={{ background: COLORS.suppress }}
                      disabled={isPending}
                      onClick={() => handleLabel(selectedCase.case_id, 0)}
                    >
                      False Positive<br />
                      <span className="font-normal text-[12px] opacity-80">Label 0 — not a real match</span>
                    </button>
                    <button
                      className="flex-1 py-4 rounded-card font-semibold text-white text-[15px] disabled:opacity-50 transition-opacity"
                      style={{ background: COLORS.escalate }}
                      disabled={isPending}
                      onClick={() => handleLabel(selectedCase.case_id, 1)}
                    >
                      True Positive<br />
                      <span className="font-normal text-[12px] opacity-80">Label 1 — genuine match</span>
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
