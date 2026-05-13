import { SectionHeader } from '../components/shared/SectionHeader'
import { AlertFilters } from '../components/alert/AlertFilters'
import { AlertTable } from '../components/alert/AlertTable'
import { RuleDistributionChart } from '../components/ows/RuleDistributionChart'
import { RuleFamilyDonut } from '../components/ows/RuleFamilyDonut'
import { useRuleDistribution } from '../hooks/useStats'

export function AlertsPage() {
  const { data: ruleDist } = useRuleDistribution()

  return (
    <div className="p-6">
      <SectionHeader title="Alerts" subtitle="All screening alerts with OWS rule and decision details" />

      {/* Charts row */}
      {ruleDist && ruleDist.length > 0 && (
        <div className="grid grid-cols-3 gap-4 mb-6">
          <div className="col-span-2 bg-surface rounded-card p-4">
            <h3 className="text-[12px] font-semibold uppercase tracking-wider text-secondary mb-3">Rule Distribution</h3>
            <RuleDistributionChart />
          </div>
          <div className="bg-surface rounded-card p-4">
            <h3 className="text-[12px] font-semibold uppercase tracking-wider text-secondary mb-3">By Family</h3>
            <RuleFamilyDonut data={ruleDist} />
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="mb-4">
        <AlertFilters />
      </div>

      {/* Table */}
      <div className="border border-border rounded-card overflow-hidden">
        <AlertTable />
      </div>
    </div>
  )
}
