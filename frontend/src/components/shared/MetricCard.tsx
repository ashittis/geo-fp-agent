interface Props {
  label: string
  value: number | string
  color?: string
  subtitle?: string
}

export function MetricCard({ label, value, color, subtitle }: Props) {
  return (
    <div className="bg-surface rounded-card p-4 min-w-[130px]">
      <div
        className="text-[36px] font-semibold leading-none tracking-tight"
        style={{ color: color || '#1A1A1A' }}
      >
        {value}
      </div>
      <div className="text-[12px] text-secondary mt-1.5 font-medium">{label}</div>
      {subtitle && <div className="text-[11px] text-secondary mt-0.5">{subtitle}</div>}
    </div>
  )
}
