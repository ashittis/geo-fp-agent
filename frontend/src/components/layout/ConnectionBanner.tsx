import { useWsStore } from '../../store/wsStore'

export function ConnectionBanner() {
  const connected = useWsStore(s => s.connected)
  if (connected) return null
  return (
    <div className="bg-[#FFF4E5] border-b border-[#FF9F0A] px-6 py-2 text-[12px] text-[#8A5200] flex items-center gap-2">
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M8 2L14 13H2L8 2Z" />
        <line x1="8" y1="7" x2="8" y2="10" />
        <circle cx="8" cy="12" r="0.6" fill="currentColor" stroke="none" />
      </svg>
      WebSocket disconnected — live feed paused. Reconnecting...
    </div>
  )
}
