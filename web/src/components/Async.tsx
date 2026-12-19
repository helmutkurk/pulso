import type { ReactNode } from 'react'
import type { AsyncState } from '../lib/useAsync'
import { ErrorState, Skeleton } from './states'

interface Props<T> {
  state: AsyncState<T>
  retry: () => void
  skeletonHeight?: number
  children: (data: T) => ReactNode
}

/** Renders loading skeleton, inline error with retry, or the ready content. */
export function Async<T>({ state, retry, skeletonHeight = 160, children }: Props<T>) {
  if (state.status === 'loading') return <Skeleton height={skeletonHeight} />
  if (state.status === 'error') return <ErrorState error={state.error} onRetry={retry} />
  return <>{children(state.data)}</>
}
