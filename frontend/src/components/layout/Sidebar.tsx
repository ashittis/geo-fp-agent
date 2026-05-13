import { NavLink } from 'react-router-dom'

const NAV = [
  { to: '/', label: 'Monitor', icon: ActivityIcon },
  { to: '/alerts', label: 'Alerts', icon: ListIcon },
  { to: '/reviews', label: 'Reviews', icon: InboxIcon },
  { to: '/about', label: 'About', icon: InfoIcon },
]

export function Sidebar() {
  return (
    <aside className="flex flex-col w-[220px] min-h-screen border-r border-border bg-white py-6 px-3 shrink-0">
      <div className="mb-8 px-3">
        <span className="text-[11px] font-semibold uppercase tracking-widest text-secondary">GEO FP Agent</span>
      </div>

      <nav className="flex flex-col gap-1 flex-1">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-btn text-sm font-medium transition-colors
              ${isActive
                ? 'bg-surface text-primary border-l-[3px] border-info pl-[9px]'
                : 'text-secondary hover:text-primary hover:bg-surface'
              }`
            }
          >
            <Icon />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="px-3 pt-4 border-t border-border mt-4">
        <span className="text-[11px] text-secondary font-mono">v2.0</span>
      </div>
    </aside>
  )
}

function ActivityIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <polyline points="1,8 3,8 5,3 7,13 9,6 11,10 13,8 15,8" />
    </svg>
  )
}

function ListIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <line x1="4" y1="5" x2="14" y2="5" />
      <line x1="4" y1="8" x2="14" y2="8" />
      <line x1="4" y1="11" x2="14" y2="11" />
      <circle cx="1.5" cy="5" r="0.8" fill="currentColor" stroke="none" />
      <circle cx="1.5" cy="8" r="0.8" fill="currentColor" stroke="none" />
      <circle cx="1.5" cy="11" r="0.8" fill="currentColor" stroke="none" />
    </svg>
  )
}

function InboxIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <rect x="1" y="2" width="14" height="12" rx="2" />
      <polyline points="1,10 4,10 5.5,12.5 10.5,12.5 12,10 15,10" />
    </svg>
  )
}

function InfoIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <circle cx="8" cy="8" r="6.5" />
      <line x1="8" y1="7" x2="8" y2="11.5" />
      <circle cx="8" cy="5" r="0.7" fill="currentColor" stroke="none" />
    </svg>
  )
}
