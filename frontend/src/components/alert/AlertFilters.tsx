import { useAlertStore } from '../../store/alertStore'

const STATUSES = ['ALL', 'NEW', 'SUPPRESSED', 'REVIEW', 'ESCALATED']
const FAMILIES = ['ALL', 'ISAN', 'ESAN', 'COUNTRY_RISK']

export function AlertFilters() {
  const { filters, setFilter, resetFilters } = useAlertStore()

  return (
    <div className="flex items-center gap-3 flex-wrap">
      <select
        className="border border-border rounded px-3 py-1.5 text-[13px] bg-white"
        value={filters.status}
        onChange={(e) => setFilter('status', e.target.value)}
      >
        {STATUSES.map((s) => (
          <option key={s} value={s}>{s === 'ALL' ? 'All Statuses' : s}</option>
        ))}
      </select>

      <select
        className="border border-border rounded px-3 py-1.5 text-[13px] bg-white"
        value={filters.rule_family}
        onChange={(e) => setFilter('rule_family', e.target.value)}
      >
        {FAMILIES.map((f) => (
          <option key={f} value={f}>{f === 'ALL' ? 'All Rule Families' : f}</option>
        ))}
      </select>

      <input
        type="text"
        placeholder="Rule code (e.g. I010)"
        className="border border-border rounded px-3 py-1.5 text-[13px] w-44"
        value={filters.rule_code}
        onChange={(e) => setFilter('rule_code', e.target.value)}
      />

      {(filters.status !== 'ALL' || filters.rule_family !== 'ALL' || filters.rule_code) && (
        <button
          className="text-[12px] text-secondary hover:text-primary"
          onClick={resetFilters}
        >
          Clear
        </button>
      )}
    </div>
  )
}
