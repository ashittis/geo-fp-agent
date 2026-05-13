import { useNavigate } from 'react-router-dom'
import { StatusBadge } from '../shared/StatusBadge'
import { RuleCodeBadge } from '../shared/RuleCodeBadge'
import { LoadingSpinner } from '../shared/LoadingSpinner'
import { useAlerts } from '../../hooks/useAlerts'
import { useAlertStore } from '../../store/alertStore'

export function AlertTable() {
  const { data, isLoading, error } = useAlerts()
  const { offset, setOffset } = useAlertStore()
  const navigate = useNavigate()

  const LIMIT = 50
  const items = data?.items ?? []
  const total = data?.total ?? 0
  const page = Math.floor(offset / LIMIT) + 1
  const pages = Math.ceil(total / LIMIT) || 1

  if (isLoading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    )
  }

  if (error) {
    return <div className="p-6 text-sm text-escalate">Error loading alerts</div>
  }

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-secondary text-sm">
        <span className="text-3xl mb-3">📭</span>
        <span>No alerts match the current filters.</span>
      </div>
    )
  }

  return (
    <div className="flex flex-col">
      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="border-b border-border text-[11px] text-secondary uppercase tracking-wider">
              <th className="text-left px-4 py-3 font-semibold">Status</th>
              <th className="text-left px-4 py-3 font-semibold">Rule</th>
              <th className="text-left px-4 py-3 font-semibold">Customer</th>
              <th className="text-left px-4 py-3 font-semibold">Previous</th>
              <th className="text-left px-4 py-3 font-semibold">New Location</th>
              <th className="text-left px-4 py-3 font-semibold">Watchlist Match</th>
              <th className="text-right px-4 py-3 font-semibold">Score</th>
              <th className="text-right px-4 py-3 font-semibold">Created</th>
            </tr>
          </thead>
          <tbody>
            {items.map((alert: any, i: number) => (
              <tr
                key={alert.alert_id}
                className={`border-b border-border hover:bg-surface cursor-pointer transition-colors ${i % 2 === 1 ? 'bg-[#FAFAFA]' : ''}`}
                onClick={() => navigate(`/alerts/${alert.alert_id}`)}
              >
                <td className="px-4 py-3">
                  <StatusBadge status={alert.status} small />
                </td>
                <td className="px-4 py-3">
                  <RuleCodeBadge ruleCode={alert.rule_code} ruleFamily={alert.rule_family} />
                </td>
                <td className="px-4 py-3">
                  <div className="font-medium">{alert.customer?.name}</div>
                </td>
                <td className="px-4 py-3 text-secondary">
                  {alert.customer?.previous_city && `${alert.customer.previous_city}, ${alert.customer.previous_country}`}
                </td>
                <td className="px-4 py-3">
                  {alert.customer?.city}, {alert.customer?.country}
                </td>
                <td className="px-4 py-3 text-secondary">
                  <div>{alert.watchlist?.name}</div>
                  <div className="text-[11px]">{alert.watchlist?.city}, {alert.watchlist?.country}</div>
                </td>
                <td className="px-4 py-3 text-right font-mono">
                  {alert.match_score != null ? alert.match_score.toFixed(2) : '—'}
                </td>
                <td className="px-4 py-3 text-right text-secondary text-[11px]">
                  {alert.created_at ? new Date(alert.created_at).toLocaleString() : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {pages > 1 && (
        <div className="flex items-center justify-between px-4 py-3 border-t border-border text-[12px] text-secondary">
          <span>Page {page} of {pages} — {total} total</span>
          <div className="flex gap-2">
            <button
              className="px-3 py-1 border border-border rounded disabled:opacity-40"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - LIMIT))}
            >
              Previous
            </button>
            <button
              className="px-3 py-1 border border-border rounded disabled:opacity-40"
              disabled={offset + LIMIT >= total}
              onClick={() => setOffset(offset + LIMIT)}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
