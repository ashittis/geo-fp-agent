import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'

export function useStats() {
  return useQuery({
    queryKey: ['stats'],
    queryFn: api.stats,
    refetchInterval: 30000,
  })
}

export function useRuleDistribution() {
  return useQuery({
    queryKey: ['ruleDistribution'],
    queryFn: api.ruleDistribution,
    refetchInterval: 30000,
  })
}

export function useMonitorStatus() {
  return useQuery({
    queryKey: ['monitorStatus'],
    queryFn: api.monitorStatus,
    refetchInterval: 5000,
  })
}
