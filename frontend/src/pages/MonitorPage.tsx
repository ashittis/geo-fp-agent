import { MetricCard } from '../components/shared/MetricCard'
import { EventFeed } from '../components/terminal/EventFeed'
import { LiveTerminal } from '../components/terminal/LiveTerminal'
import { SimulateButton } from '../components/command/SimulateButton'
import { useStats } from '../hooks/useStats'
import { useWsStore } from '../store/wsStore'
import { useMonitorStatus } from '../hooks/useStats'
import { COLORS } from '../theme/tokens'

export function MonitorPage() {
  const { data: statsData } = useStats()
  const { data: monStatus } = useMonitorStatus()
  const liveStats = useWsStore((s) => s.liveStats)

  const stats = statsData?.suppression || {}
  const suppressed = liveStats.total > 0 ? liveStats.suppressed : (stats.suppressed ?? 0)
  const review = liveStats.total > 0 ? liveStats.review : (stats.review ?? 0)
  const escalated = liveStats.total > 0 ? liveStats.escalated : (stats.escalated ?? 0)
  const total = liveStats.total > 0 ? liveStats.total : (stats.total_alerts ?? 0)
  const rate = total > 0 ? Math.round((suppressed / total) * 100) : 0

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-border shrink-0">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Monitor</h1>
          <div className="flex items-center gap-2 mt-1">
            <span
              className="w-2 h-2 rounded-full"
              style={{ background: monStatus?.running ? COLORS.suppress : COLORS.secondary }}
            />
            <span className="text-[12px] text-secondary">
              {monStatus?.running
                ? `Polling every ${monStatus.poll_interval}s — ${monStatus.pending_changes ?? 0} pending`
                : 'Monitor stopped'}
            </span>
          </div>
        </div>
        <SimulateButton />
      </div>

      {/* Stats Row */}
      <div className="flex gap-3 px-6 py-4 border-b border-border shrink-0 overflow-x-auto">
        <MetricCard label="Total Alerts" value={total} />
        <MetricCard label="Suppressed" value={suppressed} color={COLORS.suppress} />
        <MetricCard label="Review" value={review} color={COLORS.review} />
        <MetricCard label="Escalated" value={escalated} color={COLORS.escalate} />
        <MetricCard
          label="Suppression Rate"
          value={`${rate}%`}
          color={COLORS.suppress}
          subtitle="FP auto-resolved"
        />
      </div>

      {/* Main split */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left: event feed */}
        <div className="flex-1 flex flex-col overflow-hidden border-r border-border">
          <div className="px-4 py-3 border-b border-border shrink-0">
            <h2 className="text-[13px] font-semibold">Live Events</h2>
          </div>
          <EventFeed />
        </div>

        {/* Right: terminal */}
        <div className="w-[440px] shrink-0 flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b border-border shrink-0">
            <h2 className="text-[13px] font-semibold">Backend Console</h2>
          </div>
          <div className="flex-1 overflow-hidden p-4">
            <LiveTerminal />
          </div>
        </div>
      </div>
    </div>
  )
}
