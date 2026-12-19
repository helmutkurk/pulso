import { createContext, useContext } from 'react'
import type { MetricId, MetricValue } from '../api/types'

export interface ExplainerApi {
  open: (id: MetricId, value?: MetricValue | null) => void
}

export const ExplainerContext = createContext<ExplainerApi | null>(null)

export function useExplainer(): ExplainerApi {
  const ctx = useContext(ExplainerContext)
  if (!ctx) throw new Error('useExplainer must be used inside <ExplainerProvider>')
  return ctx
}
