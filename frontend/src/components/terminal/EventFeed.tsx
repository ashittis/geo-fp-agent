import { useRef, useEffect, useState } from 'react'
import { useWsStore } from '../../store/wsStore'
import { useRecentEvents } from '../../hooks/useRecentEvents'
import { EventCard } from './EventCard'

const VISIBLE_TYPES = new Set([
  'address_change_detected',
  'ows_screening_complete',
  'geo_pipeline_complete',
  'customer_processing_summary',
])

export function EventFeed() {
  const allLive = useWsStore((s) => s.events)
  const liveEvents = allLive.filter((e) => VISIBLE_TYPES.has(e.type))
  const { data: historical = [] } = useRecentEvents()
  const [paused, setPaused] = useState(false)
  const feedRef = useRef<HTMLDivElement>(null)

  // Deduplicate: live events take precedence over historical by alert_id
  const liveAlertIds = new Set(liveEvents.map((e: any) => e.alert_id).filter(Boolean))
  const filteredHistorical = historical.filter((e: any) => !liveAlertIds.has(e.alert_id))
  const events = [...liveEvents, ...filteredHistorical]

  // Auto-scroll to top when new live events arrive and not paused
  useEffect(() => {
    if (!paused && feedRef.current && liveEvents.length > 0) {
      feedRef.current.scrollTop = 0
    }
  }, [liveEvents.length, paused])

  if (events.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center text-secondary text-sm gap-3">
        <svg width="48" height="48" viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.3">
          <circle cx="24" cy="24" r="20" />
          <polyline points="8,24 14,24 18,14 22,34 26,20 30,28 34,24 40,24" />
        </svg>
        <div className="text-center">
          <div className="font-medium text-primary mb-1">No events yet</div>
          <div className="text-[12px]">Address changes will appear here in real-time.</div>
          <div className="text-[12px] mt-1">Use "Simulate Change" to trigger the pipeline.</div>
        </div>
      </div>
    )
  }

  const liveCount = liveEvents.length
  const histCount = filteredHistorical.length

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2 border-b border-border shrink-0">
        <span className="text-[12px] text-secondary">
          {liveCount > 0 && <span className="text-suppress font-medium">{liveCount} live</span>}
          {liveCount > 0 && histCount > 0 && <span className="mx-1">·</span>}
          {histCount > 0 && <span>{histCount} historical</span>}
        </span>
        <button
          className={`text-[12px] px-2 py-0.5 rounded border ${paused ? 'border-info text-info' : 'border-border text-secondary'}`}
          onClick={() => setPaused((p) => !p)}
        >
          {paused ? 'Resume' : 'Pause'}
        </button>
      </div>
      <div
        ref={feedRef}
        className="flex-1 overflow-y-auto p-4 flex flex-col gap-3"
        onMouseEnter={() => setPaused(true)}
        onMouseLeave={() => setPaused(false)}
      >
        {events.map((e: any, i: number) => (
          <div key={`${e.type}-${e.alert_id ?? e.timestamp}-${i}`} className={e._historical ? 'opacity-70' : ''}>
            <EventCard event={e} />
          </div>
        ))}
      </div>
    </div>
  )
}
