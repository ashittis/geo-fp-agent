import { useState } from 'react'
import { RULE_FAMILY_COLORS, RULE_DESCRIPTIONS } from '../../theme/tokens'

interface Props {
  ruleCode: string
  ruleFamily?: string
}

const FAMILY_BG: Record<string, string> = {
  ISAN: '#E5F0FF',
  ESAN: '#F0EAFF',
  COUNTRY_RISK: '#FFEBE9',
  UNKNOWN: '#F5F5F7',
}

function getFamily(ruleCode: string): string {
  if (ruleCode?.startsWith('I')) return 'ISAN'
  if (ruleCode?.startsWith('E')) return 'ESAN'
  if (ruleCode?.startsWith('IR') || ruleCode?.startsWith('IN')) return 'COUNTRY_RISK'
  return 'UNKNOWN'
}

export function RuleCodeBadge({ ruleCode, ruleFamily }: Props) {
  const [showTip, setShowTip] = useState(false)
  const family = ruleFamily || getFamily(ruleCode)
  const color = RULE_FAMILY_COLORS[family] || '#86868B'
  const bg = FAMILY_BG[family] || '#F5F5F7'
  const desc = RULE_DESCRIPTIONS[ruleCode]

  return (
    <span
      className="relative inline-flex items-center text-[11px] font-semibold font-mono px-2 py-0.5 rounded cursor-default"
      style={{ color, background: bg }}
      onMouseEnter={() => setShowTip(true)}
      onMouseLeave={() => setShowTip(false)}
    >
      {ruleCode}
      {showTip && desc && (
        <span className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 bg-[#1A1A1A] text-white text-[11px] px-2.5 py-1 rounded-lg whitespace-nowrap z-50 font-normal font-sans">
          {desc}
        </span>
      )}
    </span>
  )
}
