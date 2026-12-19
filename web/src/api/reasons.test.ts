import { describe, expect, it } from 'vitest'
import { plainReasons } from './reasons'

describe('plainReasons', () => {
  it('rewrites known codes at any depth and keeps the rest', () => {
    const input = { metrics: { a: { value: null, reasons: [{ code: 'labels_incomplete', text: 'Labels incomplete.' }, { code: 'other', text: 'Kept.' }] } }, epochs: [1, null] }
    expect(plainReasons(input)).toEqual({ metrics: { a: { value: null, reasons: [{ code: 'labels_incomplete', text: 'The 24-hour day is not fully recorded.' }, { code: 'other', text: 'Kept.' }] } }, epochs: [1, null] })
  })
})
