import { useEffect, useEffectEvent, useState } from 'react'
import type { ApiRequestError } from '../api/client'

export type AsyncState<T> =
  | { status: 'loading' }
  | { status: 'error'; error: ApiRequestError | Error }
  | { status: 'ready'; data: T }

type Settled<T> = { key: string; state: Exclude<AsyncState<T>, { status: 'loading' }> }

export const toError = (error: unknown): Error => (error instanceof Error ? error : new Error(String(error)))

/**
 * Runs `load` whenever `deps` change (compared by value; keep them primitives) and exposes a retry.
 * While the stored result belongs to an older key the hook reports `loading`, so no effect-time reset is needed.
 */
export function useAsync<T>(load: (signal: AbortSignal) => Promise<T>, deps: readonly (string | number | boolean | null)[]): [AsyncState<T>, () => void] {
  const [attempt, setAttempt] = useState(0)
  const [settled, setSettled] = useState<Settled<T> | null>(null)
  const key = `${JSON.stringify(deps)}#${attempt}`
  const run = useEffectEvent(load)

  useEffect(() => {
    const ctrl = new AbortController()
    run(ctrl.signal).then(
      (data) => {
        if (!ctrl.signal.aborted) setSettled({ key, state: { status: 'ready', data } })
      },
      (error: unknown) => {
        if (!ctrl.signal.aborted) setSettled({ key, state: { status: 'error', error: toError(error) } })
      },
    )
    return () => ctrl.abort()
  }, [key])

  const state: AsyncState<T> = settled && settled.key === key ? settled.state : { status: 'loading' }
  return [state, () => setAttempt((n) => n + 1)]
}
