import { useParams, Link } from 'react-router-dom'
import { useAlertDetail } from '../hooks/useAlerts'
import { LoadingSpinner } from '../components/shared/LoadingSpinner'
import { StatusBadge } from '../components/shared/StatusBadge'
import { RuleCodeBadge } from '../components/shared/RuleCodeBadge'
import { OWSRuleCard } from '../components/decision/OWSRuleCard'
import { DecisionBanner } from '../components/decision/DecisionBanner'
import { XGBoostPanel } from '../components/decision/XGBoostPanel'
import { AlertMap } from '../components/map/AlertMap'
import { PipelineStepper } from '../components/pipeline/PipelineStepper'
import { useLabelCase } from '../hooks/useReviews'

const SIGNAL_TO_STATUS: Record<string, string> = {
  GEO_MISMATCH: 'SUPPRESSED',
  UNCERTAIN: 'REVIEW',
  GEO_MATCH: 'ESCALATED',
}

export function AlertDetailPage() {
  const { id } = useParams()
  const { data: alert, isLoading } = useAlertDetail(id)
  const { mutate: labelCase, isPending: labelling } = useLabelCase()

  if (isLoading) {
    return <div className="flex justify-center py-20"><LoadingSpinner size={32} /></div>
  }
  if (!alert || alert.error) {
    return <div className="p-6 text-sm text-escalate">Alert not found.</div>
  }

  const caseData = alert.case || {}
  const prob = caseData.risk_score ?? 0
  const signal = caseData.final_decision ?? ''
  const status = SIGNAL_TO_STATUS[signal] || alert.status
  const confidence = signal === 'GEO_MISMATCH' ? 1 - prob : prob

  const hasFV = alert.feature_vector && alert.feature_vector.length === 11
  const hasShap = alert.shap_contributions && Object.keys(alert.shap_contributions).length > 0

  return (
    <div className="p-6 max-w-[1100px] mx-auto">
      {/* Back link */}
      <Link to="/alerts" className="text-[12px] text-secondary hover:text-primary flex items-center gap-1 mb-4">
        <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
          <polyline points="10,4 6,8 10,12" />
        </svg>
        Back to Alerts
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between mb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <StatusBadge status={status} />
            <RuleCodeBadge ruleCode={alert.rule_code} ruleFamily={alert.rule_family} />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {alert.customer?.name} vs {alert.watchlist?.name}
          </h1>
          <div className="text-[12px] text-secondary mt-1 font-mono">{alert.alert_id}</div>
        </div>
        <div className="text-right text-[12px] text-secondary">
          {alert.created_at && new Date(alert.created_at).toLocaleString()}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Left column (2/3) */}
        <div className="col-span-2 flex flex-col gap-6">

          {/* OWS Rule Card */}
          <OWSRuleCard
            ruleCode={alert.rule_code}
            ruleFamily={alert.rule_family}
            matchScore={alert.match_score}
            checkedFields={alert.match_fields?.checked_fields}
          />

          {/* Pipeline Stepper */}
          <div>
            <h2 className="text-[13px] font-semibold uppercase tracking-wider text-secondary mb-3">Pipeline Trace</h2>
            <PipelineStepper alert={alert} />
          </div>

          {/* XGBoost Panel */}
          {hasFV && (
            <XGBoostPanel
              probability={prob}
              shap={hasShap ? alert.shap_contributions : {}}
              featureVector={alert.feature_vector}
            />
          )}

          {/* Decision Banner */}
          {signal && (
            <DecisionBanner
              signal={signal}
              probability={prob}
              confidence={confidence}
              action={signal === 'GEO_MISMATCH' ? 'auto_suppress' : signal === 'UNCERTAIN' ? 'analyst_review' : 'escalate'}
            />
          )}

          {/* Analyst labelling (REVIEW cases) */}
          {status === 'REVIEW' && caseData.case_id && caseData.analyst_label == null && (
            <div className="border border-border rounded-card p-4">
              <div className="text-[13px] font-semibold mb-3">Analyst Decision Required</div>
              <div className="flex gap-3">
                <button
                  className="flex-1 py-3 rounded-btn font-semibold text-white text-[14px] disabled:opacity-50"
                  style={{ background: '#30D158' }}
                  disabled={labelling}
                  onClick={() => labelCase({ caseId: caseData.case_id, label: 0 })}
                >
                  False Positive (Label 0)
                </button>
                <button
                  className="flex-1 py-3 rounded-btn font-semibold text-white text-[14px] disabled:opacity-50"
                  style={{ background: '#FF3B30' }}
                  disabled={labelling}
                  onClick={() => labelCase({ caseId: caseData.case_id, label: 1 })}
                >
                  True Positive (Label 1)
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Right column (1/3) */}
        <div className="flex flex-col gap-6">

          {/* Customer card */}
          <div className="bg-surface rounded-card border border-border p-4">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-info mb-3">Customer</div>
            <div className="font-semibold text-[16px] mb-2">{alert.customer?.name}</div>
            <div className="text-[13px] space-y-1">
              <div><span className="text-secondary">City:</span> {alert.customer?.city}</div>
              <div><span className="text-secondary">Country:</span> <span className="font-mono">{alert.customer?.country}</span></div>
              {alert.customer?.previous_city && (
                <div><span className="text-secondary">Previous:</span> {alert.customer.previous_city}, {alert.customer.previous_country}</div>
              )}
              {alert.customer?.nationality && (
                <div><span className="text-secondary">Nationality:</span> <span className="font-mono">{alert.customer.nationality}</span></div>
              )}
              {alert.customer?.dob && (
                <div><span className="text-secondary">DOB:</span> {alert.customer.dob}</div>
              )}
            </div>
          </div>

          {/* Watchlist card */}
          <div className="bg-surface rounded-card border border-border p-4">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-escalate mb-3">Watchlist Entry</div>
            <div className="font-semibold text-[16px] mb-2">{alert.watchlist?.name}</div>
            <div className="text-[13px] space-y-1">
              <div><span className="text-secondary">City:</span> {alert.watchlist?.city}</div>
              <div><span className="text-secondary">Country:</span> <span className="font-mono">{alert.watchlist?.country}</span></div>
              {alert.watchlist?.entity_type && (
                <div><span className="text-secondary">Type:</span> {alert.watchlist.entity_type}</div>
              )}
              {alert.watchlist?.sanction_type && (
                <div><span className="text-secondary">Sanction:</span> {alert.watchlist.sanction_type}</div>
              )}
              {alert.watchlist?.risk_level && (
                <div><span className="text-secondary">Risk:</span> {alert.watchlist.risk_level}</div>
              )}
            </div>
          </div>

          {/* Map */}
          <AlertMap
            customer={alert.customer?.lat != null ? {
              lat: alert.customer.lat,
              lon: alert.customer.lon,
              city: alert.customer.city,
              country: alert.customer.country,
              label: 'Customer',
            } : null}
            watchlist={alert.watchlist?.lat != null ? {
              lat: alert.watchlist.lat,
              lon: alert.watchlist.lon,
              city: alert.watchlist.city,
              country: alert.watchlist.country,
              label: 'Watchlist',
            } : null}
          />
        </div>
      </div>
    </div>
  )
}
