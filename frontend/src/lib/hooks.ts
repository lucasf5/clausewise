import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSyncExternalStore } from 'react'
import { api } from './api'
import { session } from './session'
import type { Answer, ContractDetail, ContractSummary, SearchHit, Session } from './types'

export function useSession(): Session | null {
  return useSyncExternalStore(session.subscribe, session.get)
}

export function useAuth(mode: 'login' | 'register') {
  return useMutation({
    mutationFn: (payload: Record<string, string>) =>
      api<Session>(`/auth/${mode}`, { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: (data) => session.set(data),
  })
}

const isPending = (status: ContractSummary['status']) => status === 'queued' || status === 'processing'

export function useContracts() {
  return useQuery({
    queryKey: ['contracts'],
    queryFn: () => api<ContractSummary[]>('/contracts'),
    refetchInterval: (query) => (query.state.data?.some((contract) => isPending(contract.status)) ? 1500 : false),
  })
}

export function useContract(id: string) {
  return useQuery({
    queryKey: ['contract', id],
    queryFn: () => api<ContractDetail>(`/contracts/${id}`),
    refetchInterval: (query) => (query.state.data && isPending(query.state.data.status) ? 1500 : false),
  })
}

export function useUpload() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return api<ContractSummary>('/contracts', { method: 'POST', body: form })
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['contracts'] }),
  })
}

export function useDeleteContract() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api<undefined>(`/contracts/${id}`, { method: 'DELETE' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['contracts'] }),
  })
}

export function useAsk(id: string) {
  return useMutation({
    mutationFn: (question: string) =>
      api<Answer>(`/contracts/${id}/questions`, { method: 'POST', body: JSON.stringify({ question }) }),
  })
}

export function useSearch(query: string) {
  return useQuery({
    queryKey: ['search', query],
    enabled: query.trim().length >= 2,
    queryFn: () => api<SearchHit[]>(`/search?${new URLSearchParams({ q: query })}`),
  })
}
