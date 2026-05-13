import { StatusBadge } from '../shared/StatusBadge'
import { RuleCodeBadge } from '../shared/RuleCodeBadge'
import type { WsEvent } from '../../store/wsStore'

const SIGNAL_TO_STATUS: Record<string, string> = {
  GEO_MISMATCH: 'SUPPRESSED',
  UNCERTAIN: 'REVIEW',
  GEO_MATCH: 'ESCALATED',
}

interface Props {
  event: WsEvent
}

export function EventCard({ event }: Props) {
  if (event.type === 'address_change_detected') {
    return (
      <div className="bg-white border border-border rounded-card p-4">
        <div className="flex items-start justify-between gap-3 mb-2">
          <div>
            <span className="font-semibold text-[15px]">{event.customer_name}</span>
            <span className="ml-2 text-[11px] font-mono text-secondary">{event.customer_id?.slice(0, 8)}…</span>
          </div>
          <span className="text-[11px] text-secondary shrink-0">{event.timestamp}</span>
        </div>
        <div className="flex items-center gap-2 text-sm text-secondary">
          <span>{event.old_city}, {event.old_country}</span>
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <line x1="2" y1="8" x2="14" y2="8" /><polyline points="10,4 14,8 10,12" />
          </svg>
          <span className="text-primary font-medium">{event.new_city}, {event.new_country}</span>
        </div>
        <div className="mt-2">
          <span className="text-[11px] bg-surface text-secondary px-2 py-0.5 rounded font-medium">
            Address Change Detected
          </span>
        </div>
      </div>
    )
  }

  if (event.type === 'ows_screening_complete') {
    return (
      <div className="bg-white border border-border rounded-card p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="text-[13px] font-semibold text-secondary">OWS Screening</span>
          <span className="text-[11px] text-secondary">{event.timestamp}</span>
        </div>
        <div className="grid grid-cols-3 gap-3 text-center">
          <div>
            <div className="text-[22px] font-semibold">{event.rules_evaluated}</div>
            <div className="text-[11px] text-secondary">Rules Evaluated</div>
          </div>
          <div>
            <div className="text-[22px] font-semibold text-info">{event.matches_found}</div>
            <div className="text-[11px] text-secondary">Matches Found</div>
          </div>
          <div>
            <div className="text-[22px] font-semibold">{event.candidates_screened}</div>
            <div className="text-[11px] text-secondary">Candidates</div>
          </div>
        </div>
        {event.rules_triggered?.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-3">
            {event.rules_triggered.map((r: string) => (
              <RuleCodeBadge key={r} ruleCode={r} />
            ))}
          </div>
        )}
      </div>
    )
  }

  if (event.type === 'geo_pipeline_complete') {
    const status = SIGNAL_TO_STATUS[event.signal] || 'REVIEW'
    return (
      <div className="bg-white border border-border rounded-card p-4">
        <div className="flex items-start justify-between gap-3 mb-3">
          <div className="flex items-center gap-2">
            <StatusBadge status={status} small />
            <RuleCodeBadge ruleCode={event.rule_code} ruleFamily={event.rule_family} />
            <span className="text-[11px] text-secondary">
              Alert {event.alert_index}/{event.alert_total}
            </span>
          </div>
          <span className="text-[11px] text-secondary shrink-0">{event.timestamp}</span>
        </div>
        <div className="flex gap-4 text-sm">
          <div>
            <div className="text-[11px] text-secondary mb-0.5">Customer</div>
            <div className="font-medium">{event.customer_name}</div>
            <div className="text-secondary text-[12px]">{event.customer_city}, {event.customer_country}</div>
          </div>
          <div className="text-secondary self-center text-lg">→</div>
          <div>
            <div className="text-[11px] text-secondary mb-0.5">Watchlist</div>
            <div className="font-medium">{event.watchlist_name}</div>
            <div className="text-secondary text-[12px]">{event.watchlist_city}, {event.watchlist_country}</div>
          </div>
        </div>
        <div className="flex gap-4 mt-3 pt-3 border-t border-border text-[12px]">
          {event.distance_km && (
            <span className="text-secondary">
              Distance: <span className="text-primary font-medium">{event.distance_km.toFixed(0)} km</span>
            </span>
          )}
          <span className="text-secondary">
            Probability: <span className="font-mono font-medium" style={{ color: status === 'SUPPRESSED' ? '#30D158' : status === 'ESCALATED' ? '#FF3B30' : '#FF9F0A' }}>
              {event.geo_match_probability?.toFixed(4)}
            </span>
          </span>
        </div>
      </div>
    )
  }

  if (event.type === 'customer_processing_summary') {
    return (
      <div className="bg-surface border border-border rounded-card p-4">
        <div className="flex items-center justify-between mb-3">
          <span className="font-semibold text-[14px]">{event.customer_name} — Summary</span>
          <span className="text-[11px] text-secondary">{event.processing_ms}ms</span>
        </div>
        <div className="flex gap-4">
          <span className="text-[12px]">
            <span className="font-semibold text-suppress">{event.suppressed}</span>
            <span className="text-secondary ml-1">Suppressed</span>
          </span>
          <span className="text-[12px]">
            <span className="font-semibold text-review">{event.review}</span>
            <span className="text-secondary ml-1">Review</span>
          </span>
          <span className="text-[12px]">
            <span className="font-semibold text-escalate">{event.escalated}</span>
            <span className="text-secondary ml-1">Escalated</span>
          </span>
          <span className="text-[12px]">
            <span className="font-semibold">{event.total_alerts}</span>
            <span className="text-secondary ml-1">Total</span>
          </span>
        </div>
      </div>
    )
  }

  return null
}
