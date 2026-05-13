import { RULE_FAMILY_COLORS, RULE_DESCRIPTIONS } from '../../theme/tokens'

interface Props {
  ruleCode: string
  ruleFamily: string
  matchScore?: number
  matchFields?: any
  checkedFields?: string[]
}

export function OWSRuleCard({ ruleCode, ruleFamily, matchScore, checkedFields }: Props) {
  const color = RULE_FAMILY_COLORS[ruleFamily] || '#86868B'
  const desc = RULE_DESCRIPTIONS[ruleCode] || ruleCode

  return (
    <div className="bg-surface rounded-card border border-border p-4">
      <div className="text-[11px] font-semibold uppercase tracking-wider text-secondary mb-3">OWS Rule Triggered</div>

      <div className="flex items-center gap-3 mb-4">
        <span
          className="text-[22px] font-bold font-mono"
          style={{ color }}
        >
          {ruleCode}
        </span>
        <div>
          <span
            className="text-[11px] font-semibold px-2 py-0.5 rounded"
            style={{ color, background: `${color}18` }}
          >
            {ruleFamily}
          </span>
          <div className="text-[12px] text-secondary mt-1">{desc}</div>
        </div>
      </div>

      {checkedFields && checkedFields.length > 0 && (
        <div className="mb-4">
          <div className="text-[11px] text-secondary mb-2">Fields Checked</div>
          <div className="flex flex-wrap gap-1.5">
            {checkedFields.map((f) => (
              <span key={f} className="text-[11px] bg-white border border-border px-2 py-0.5 rounded font-medium">
                {f}
              </span>
            ))}
          </div>
          <div className="text-[11px] text-secondary mt-2 italic">
            Note: OWS reports which fields the rule checks, not which specific field triggered the match.
          </div>
        </div>
      )}

      {matchScore != null && (
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-[12px] text-secondary">Name Match Score</span>
            <span className="text-[13px] font-semibold font-mono">{matchScore.toFixed(3)}</span>
          </div>
          <div className="w-full h-2 bg-[#E5E5E5] rounded-full overflow-hidden">
            <div
              className="h-full rounded-full"
              style={{
                width: `${matchScore * 100}%`,
                background: matchScore >= 0.75 ? color : '#E5E5E5',
              }}
            />
          </div>
          <div className="flex justify-between text-[10px] text-secondary mt-1">
            <span>0.00</span>
            <span className="text-[10px]" style={{ color }}>threshold: 0.75</span>
            <span>1.00</span>
          </div>
        </div>
      )}
    </div>
  )
}
