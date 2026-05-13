import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../../api/client'

export function SimulateButton() {
  const [open, setOpen] = useState(false)
  const [n, setN] = useState(1)
  const qc = useQueryClient()

  const { mutate, isPending, data } = useMutation({
    mutationFn: (count: number) => api.simulate(count),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['alerts'] })
      qc.invalidateQueries({ queryKey: ['stats'] })
      setTimeout(() => setOpen(false), 2000)
    },
  })

  return (
    <div className="relative">
      <button
        className="flex items-center gap-2 bg-info text-white text-[13px] font-medium px-4 py-2 rounded-btn hover:bg-[#0055AA] transition-colors"
        onClick={() => setOpen((o) => !o)}
      >
        <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
          <polyline points="5,3 5,13 13,8" />
        </svg>
        Simulate Change
      </button>

      {open && (
        <div className="absolute right-0 top-full mt-2 w-64 bg-white border border-border rounded-card shadow-lg p-4 z-50">
          <div className="text-[13px] font-semibold mb-3">Simulate Address Changes</div>
          <div className="flex items-center gap-3 mb-4">
            <label className="text-[12px] text-secondary whitespace-nowrap">Changes (1–10)</label>
            <input
              type="number"
              min={1}
              max={10}
              value={n}
              onChange={(e) => setN(Math.max(1, Math.min(10, parseInt(e.target.value) || 1)))}
              className="w-16 border border-border rounded px-2 py-1 text-[13px] text-center"
            />
          </div>
          {data && (
            <div className="text-[12px] text-suppress mb-3">
              ✓ Simulated {data.simulated} change{data.simulated !== 1 ? 's' : ''}
            </div>
          )}
          <div className="flex gap-2">
            <button
              className="flex-1 bg-info text-white text-[13px] font-medium py-1.5 rounded-btn hover:bg-[#0055AA] disabled:opacity-50"
              onClick={() => mutate(n)}
              disabled={isPending}
            >
              {isPending ? 'Running…' : 'Run'}
            </button>
            <button
              className="px-3 text-secondary text-[13px] hover:text-primary"
              onClick={() => setOpen(false)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
