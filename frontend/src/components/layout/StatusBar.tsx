import { useEffect, useState } from 'react'
import { useWsStore } from '../../store/wsStore'

export function StatusBar() {
  const [time, setTime] = useState(new Date())
  const connected = useWsStore(s => s.connected)

  useEffect(() => {
    const id = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(id)
  }, [])

  return (
    <div className="h-10 border-b border-border flex items-center justify-between px-6 shrink-0 bg-white">
      <span className="text-[13px] font-medium text-primary">GEO False Positive Agent</span>
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-1.5">
          <span
            className="w-2 h-2 rounded-full"
            style={{ background: connected ? '#30D158' : '#86868B' }}
          />
          <span className="text-[12px] text-secondary">
            {connected ? 'Live' : 'Disconnected'}
          </span>
        </div>
        <span className="text-[12px] font-mono text-secondary">
          {time.toLocaleTimeString()}
        </span>
      </div>
    </div>
  )
}
