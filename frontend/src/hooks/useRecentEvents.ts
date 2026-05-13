import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'

export function useRecentEvents() {
  return useQuery({
    queryKey: ['events', 'recent'],
    queryFn: () => api.recentEvents(),
    staleTime: 30_000,
    refetchInterval: 30_000,
  })
}
