import { create } from 'zustand'

interface AlertFilters {
  status: string
  rule_family: string
  rule_code: string
  search: string
}

interface AlertState {
  filters: AlertFilters
  offset: number
  setFilter: <K extends keyof AlertFilters>(key: K, value: AlertFilters[K]) => void
  setOffset: (n: number) => void
  resetFilters: () => void
}

const DEFAULT_FILTERS: AlertFilters = {
  status: 'ALL',
  rule_family: 'ALL',
  rule_code: '',
  search: '',
}

export const useAlertStore = create<AlertState>((set) => ({
  filters: DEFAULT_FILTERS,
  offset: 0,

  setFilter: (key, value) =>
    set((s) => ({ filters: { ...s.filters, [key]: value }, offset: 0 })),

  setOffset: (n) => set({ offset: n }),

  resetFilters: () => set({ filters: DEFAULT_FILTERS, offset: 0 }),
}))
