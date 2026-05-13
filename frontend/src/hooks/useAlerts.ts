import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { useAlertStore } from '../store/alertStore'

export function useAlerts() {
  const { filters, offset } = useAlertStore()

  const params: Record<string, string | number> = { limit: 50, offset }
  if (filters.status !== 'ALL') params.status = filters.status
  if (filters.rule_family !== 'ALL') params.rule_family = filters.rule_family
  if (filters.rule_code) params.rule_code = filters.rule_code

  return useQuery({
    queryKey: ['alerts', params],
    queryFn: () => api.alerts(params),
    refetchInterval: 15000,
  })
}

export function useAlertDetail(id: string | undefined) {
  return useQuery({
    queryKey: ['alert', id],
    queryFn: () => api.alertDetail(id!),
    enabled: !!id,
  })
}
