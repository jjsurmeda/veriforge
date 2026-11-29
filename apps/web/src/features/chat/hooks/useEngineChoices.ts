import { useQuery } from '@tanstack/react-query'

import { listDecisionModelsDecisionModelsGet, listRerankersRerankersGet } from '../../../generated/sdk.gen'
import { unwrap } from '../../../lib/api'

export function useDecisionModels() {
  return useQuery({
    queryKey: ['decision-models'],
    queryFn: async () => unwrap(await listDecisionModelsDecisionModelsGet()),
    staleTime: 60_000,
  })
}

export function useRerankers() {
  return useQuery({
    queryKey: ['rerankers'],
    queryFn: async () => unwrap(await listRerankersRerankersGet()),
    staleTime: 60_000,
  })
}
