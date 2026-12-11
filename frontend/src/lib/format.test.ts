import { describe, expect, it } from 'vitest'
import { highlight, riskLevel } from './format'

describe('riskLevel', () => {
  it('maps scores to review bands', () => {
    expect(riskLevel(null)).toBeNull()
    expect(riskLevel(10)?.tone).toBe('low')
    expect(riskLevel(20)?.tone).toBe('medium')
    expect(riskLevel(75)?.label).toBe('High risk')
  })
})

describe('highlight', () => {
  const text = '5.1. The supplier is liable\nwithout any limit for damages.'

  it('finds evidence even when whitespace differs', () => {
    expect(highlight(text, '…liable without any limit…')).toEqual({
      before: '5.1. The supplier is ',
      match: 'liable without any limit',
      after: ' for damages.',
    })
  })

  it('returns null when the evidence is not in the clause', () => {
    expect(highlight(text, 'unrelated sentence')).toBeNull()
    expect(highlight(text, null)).toBeNull()
  })
})
