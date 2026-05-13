const BASE = '/api'

export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API ${res.status}: ${text}`)
  }
  return res.json()
}

export const api = {
  health: () => apiFetch<any>('/health'),
  stats: () => apiFetch<any>('/stats'),
  ruleDistribution: () => apiFetch<any[]>('/rules/distribution'),
  alerts: (params: Record<string, string | number> = {}) => {
    const qs = new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))
    return apiFetch<any>(`/alerts?${qs}`)
  },
  alertDetail: (id: string) => apiFetch<any>(`/alerts/${id}`),
  pendingReviews: () => apiFetch<any>('/reviews/pending'),
  labelCase: (caseId: string, label: number) =>
    apiFetch<any>(`/reviews/${caseId}/label`, {
      method: 'POST',
      body: JSON.stringify({ label }),
    }),
  simulate: (n: number) =>
    apiFetch<any>('/simulate', { method: 'POST', body: JSON.stringify({ n }) }),
  monitorStatus: () => apiFetch<any>('/monitor/status'),
  recentEvents: () => apiFetch<any[]>('/events/recent'),
}
