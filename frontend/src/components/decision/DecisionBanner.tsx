import { SIGNAL_COLORS, SIGNAL_LABELS } from '../../theme/tokens'

interface Props {
  signal: string
  probability: number
  confidence: number
  action: string
  explanation?: string
}

const ACTION_LABELS: Record<string, string> = {
  auto_suppress: 'Auto Suppressed',
  analyst_review: 'Sent to Review',
  escalate: 'Escalated',
}

export function DecisionBanner({ signal, probability, confidence, action, explanation }: Props) {
  const color = SIGNAL_COLORS[signal] || '#86868B'
  const label = SIGNAL_LABELS[signal] || signal

  const sentences = explanation
    ? explanation.split('. ').map((s) => s.trim()).filter(Boolean)
    : []

  return (
    <div className="rounded-card overflow-hidden border border-border">
      {/* Colored header band */}
      <div
        className="px-6 py-5 text-white"
        style={{ background: color }}
      >
        <div className="flex items-center justify-between">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-widest opacity-80 mb-1">Decision</div>
            <div className="text-[22px] font-bold tracking-tight">{label}</div>
          </div>
          <div className="text-right">
            <div className="text-[40px] font-bold leading-none font-mono">{probability.toFixed(4)}</div>
            <div className="text-[12px] opacity-80 mt-1">Confidence: {(confidence * 100).toFixed(1)}%</div>
          </div>
        </div>
        <div className="mt-3 text-[13px] opacity-90">{ACTION_LABELS[action] || action}</div>
      </div>

      {/* Explanation */}
      {sentences.length > 0 && (
        <div className="px-6 py-4 bg-white">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-secondary mb-2">Explanation</div>
          <ul className="space-y-1">
            {sentences.map((s, i) => (
              <li key={i} className="flex items-start gap-2 text-[13px]">
                <span className="mt-[3px] w-1.5 h-1.5 rounded-full shrink-0" style={{ background: color }} />
                <span>{s}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
