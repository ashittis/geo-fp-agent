interface Props {
  title: string
  subtitle?: string
}

export function SectionHeader({ title, subtitle }: Props) {
  return (
    <div className="mb-6">
      <h2 className="text-2xl font-semibold text-primary tracking-tight">{title}</h2>
      {subtitle && <p className="text-secondary text-sm mt-1">{subtitle}</p>}
    </div>
  )
}
