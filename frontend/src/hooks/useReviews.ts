import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'

export function useReviews() {
  return useQuery({
    queryKey: ['reviews'],
    queryFn: api.pendingReviews,
    refetchInterval: 15000,
  })
}

export function useLabelCase() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ caseId, label }: { caseId: string; label: number }) =>
      api.labelCase(caseId, label),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['reviews'] })
      qc.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}
