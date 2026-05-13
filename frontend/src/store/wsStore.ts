import { create } from 'zustand'

export interface WsEvent {
  type: string
  timestamp?: string
  [key: string]: any
}

interface WsState {
  connected: boolean
  events: WsEvent[]
  liveStats: {
    suppressed: number
    review: number
    escalated: number
    total: number
    suppression_rate: number
  }
  setConnected: (v: boolean) => void
  pushEvent: (e: WsEvent) => void
  clearEvents: () => void
}

export const useWsStore = create<WsState>((set) => ({
  connected: false,
  events: [],
  liveStats: { suppressed: 0, review: 0, escalated: 0, total: 0, suppression_rate: 0 },

  setConnected: (v) => set({ connected: v }),

  pushEvent: (e) =>
    set((state) => {
      const events = [e, ...state.events].slice(0, 500)
      if (e.type === 'stats_update') {
        return {
          events,
          liveStats: {
            suppressed: e.suppressed ?? state.liveStats.suppressed,
            review: e.review ?? state.liveStats.review,
            escalated: e.escalated ?? state.liveStats.escalated,
            total: e.total ?? state.liveStats.total,
            suppression_rate: e.suppression_rate ?? state.liveStats.suppression_rate,
          },
        }
      }
      return { events }
    }),

  clearEvents: () => set({ events: [] }),
}))
