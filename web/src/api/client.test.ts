import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiRequestError, FIXTURE_MODE } from './client'
import { fixtureResponse } from './fixtures'
import type { DaySummary } from './types'

afterEach(() => vi.unstubAllGlobals())

describe('client', () => {
  it('does not use fixtures unless explicitly enabled in dev', () => {
    expect(FIXTURE_MODE).toBe(false)
  })

  it('calls /api with query parameters', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ metric_id: 'rmssd' }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await api.trend('rmssd', 7)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/trends/rmssd?days=7')
  })

  it('maps API error bodies to ApiRequestError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: 'ack_required', message: 'ack missing', details: null } }), { status: 422 })))
    await expect(api.startSync({ ack: true })).rejects.toMatchObject({ status: 422, code: 'ack_required', message: 'ack missing' })
  })

  it('reports an unreachable server as a network error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')))
    const err = await api.health().catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiRequestError)
    expect((err as ApiRequestError).code).toBe('network')
  })

  it('sends ack explicitly in the POST body', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 202 }))
    vi.stubGlobal('fetch', fetchMock)
    await api.startSync({ ack: false })
    const init = fetchMock.mock.calls[0][1] as RequestInit
    expect(init.method).toBe('POST')
    expect(init.body).toBe('{"ack":false}')
  })
})

describe('fixture backend', () => {
  it('serves day summaries by date and metric info by id', () => {
    const day = fixtureResponse('GET', '/api/days/2024-01-29', new URLSearchParams()) as DaySummary
    expect(day.date).toBe('2024-01-29')
    expect(fixtureResponse('GET', '/api/metrics/readiness_score', new URLSearchParams())).toMatchObject({ id: 'readiness_score' })
  })
  it('slices trends to the requested range', () => {
    const t = fixtureResponse('GET', '/api/trends/rmssd', new URLSearchParams({ days: '7' })) as { points: unknown[] }
    expect(t.points).toHaveLength(7)
  })
})

it('anchors historical trends to the selected date', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)
  await api.trend('rmssd', 7, undefined, '2024-01-10')
  expect(fetchMock.mock.calls[0][0]).toBe('/api/trends/rmssd?days=7&to=2024-01-10')
})
