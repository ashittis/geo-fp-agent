import { useEffect, useRef, useState } from 'react'
import { useWsStore } from '../../store/wsStore'

export function LiveTerminal() {
  const events = useWsStore((s) => s.events)
  const [lines, setLines] = useState<string[]>([])
  const bottomRef = useRef<HTMLDivElement>(null)
  const lastSeenRef = useRef(0)

  useEffect(() => {
    const newEvents = events.slice(0, events.length - lastSeenRef.current)
    if (newEvents.length === 0) return
    lastSeenRef.current = events.length

    for (const e of [...newEvents].reverse()) {
      if (e.type === 'address_change_detected') {
        // New case starting — clear the console
        setLines([])
        lastSeenRef.current = events.length
        break
      }
    }

    const termLines: string[] = []
    for (const e of [...newEvents].reverse()) {
      if (e.type === 'terminal_output' && e.text) {
        termLines.push(...e.text.split('\n'))
      }
    }

    if (termLines.length > 0) {
      setLines((prev) => [...prev, ...termLines].slice(-500))
    }
  }, [events.length])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [lines])

  return (
    <div className="bg-[#FAFAFA] border border-border rounded-card overflow-hidden flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-2 border-b border-border bg-surface shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-2.5 h-2.5 rounded-full bg-[#FF3B30]" />
          <div className="w-2.5 h-2.5 rounded-full bg-[#FF9F0A]" />
          <div className="w-2.5 h-2.5 rounded-full bg-[#30D158]" />
          <span className="text-[12px] text-secondary ml-2">Backend Console</span>
        </div>
        <button
          className="text-[11px] text-secondary hover:text-primary"
          onClick={() => setLines([])}
        >
          Clear
        </button>
      </div>
      <div
        className="font-mono text-[11px] leading-relaxed p-4 overflow-y-auto flex-1 text-[#1A1A1A]"
        style={{ whiteSpace: 'pre', wordBreak: 'keep-all' }}
      >
        {lines.length === 0 ? (
          <span className="text-secondary">No output yet...</span>
        ) : (
          lines.map((line, i) => {
            // Colour key marker lines
            const isHeader = line.includes('═══') || line.includes('───')
            const isMatch = line.includes('✓ MATCH') || line.includes('✓ PASS')
            const isNoMatch = line.includes('✗ NO MATCH') || line.includes('✗ FAIL')
            const isDecision = line.includes('FALSE POSITIVE') || line.includes('TRUE MATCH') || line.includes('UNCERTAIN →')
            const isNode = /\[N-0[2-9]\]/.test(line)

            let color = '#1A1A1A'
            if (isHeader) color = '#8E8E93'
            else if (isMatch) color = '#30D158'
            else if (isNoMatch) color = '#8E8E93'
            else if (isDecision && line.includes('FALSE POSITIVE')) color = '#30D158'
            else if (isDecision && line.includes('TRUE MATCH')) color = '#FF3B30'
            else if (isDecision && line.includes('UNCERTAIN')) color = '#FF9F0A'
            else if (isNode) color = '#0066CC'

            return (
              <div key={i} style={{ color }}>
                {line || '\u00A0'}
              </div>
            )
          })
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
