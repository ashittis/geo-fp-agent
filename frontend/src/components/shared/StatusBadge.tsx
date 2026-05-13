import { STATUS_COLORS, STATUS_BG } from '../../theme/tokens'

interface Props {
  status: string
  small?: boolean
}

const STATUS_LABEL: Record<string, string> = {
  SUPPRESSED: 'SUPPRESSED',
  REVIEW: 'REVIEW',
  ESCALATED: 'ESCALATED',
  NEW: 'NEW',
  GEO_MISMATCH: 'SUPPRESS',
  UNCERTAIN: 'REVIEW',
  GEO_MATCH: 'ESCALATE',
}

export function StatusBadge({ status, small }: Props) {
  const color = STATUS_COLORS[status] || '#86868B'
  const bg = STATUS_BG[status] || '#F5F5F7'
  const label = STATUS_LABEL[status] || status

  return (
    <span
      className={`inline-flex items-center font-semibold rounded-full tracking-wide ${small ? 'text-[10px] px-2 py-0.5' : 'text-[11px] px-2.5 py-1'}`}
      style={{ color, background: bg }}
    >
      {label}
    </span>
  )
}
