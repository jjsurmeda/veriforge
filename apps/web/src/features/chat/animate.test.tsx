import { act, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { Typed } from './animate'

const ANSWER = 'Victor Frankenstein is the creator of a rational creature, delivered in one burst after review.'

describe('Typed', () => {
  beforeEach(() => {
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({ matches: false, media: query } as MediaQueryList))
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  })
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })

  it('reveals a whole answer gradually, even after the run has finished', () => {
    const { container, rerender } = render(<Typed text="" active render={(t) => <p>{t}</p>} />)
    // The reviewed answer lands as one delta, then the run completes (active stays true for that message).
    rerender(<Typed text={ANSWER} active render={(t) => <p>{t}</p>} />)
    const lengths: number[] = []
    for (let i = 0; i < 8; i++) {
      act(() => { vi.advanceTimersByTime(16) })
      lengths.push(container.textContent?.length ?? 0)
    }
    expect(lengths[0]).toBeGreaterThan(0)
    expect(lengths[7]).toBeLessThan(ANSWER.length)
    expect(lengths).toEqual([...lengths].sort((a, b) => a - b))
    expect(new Set(lengths).size).toBeGreaterThan(4) // grows a few characters per frame, not in one jump
    act(() => { vi.advanceTimersByTime(3000) })
    expect(container.textContent).toBe(ANSWER)
  })

  it('shows saved answers at once', () => {
    const { container } = render(<Typed text={ANSWER} active={false} render={(t) => <p>{t}</p>} />)
    expect(container.textContent).toBe(ANSWER)
  })
})
