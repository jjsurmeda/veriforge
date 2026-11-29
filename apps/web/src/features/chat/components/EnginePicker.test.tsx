import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { EnginePicker } from './EnginePicker'

vi.mock('../hooks/useEngineChoices', () => ({
  useDecisionModels: () => ({
    data: [
      { id: 'typesafe/jev-1.13', price_in_per_m: 0.042, context_window: 262144, is_default: true },
      { id: 'google/gemini-decision-1', price_in_per_m: 0.1, context_window: 262144, is_default: false },
    ],
  }),
  useRerankers: () => ({
    data: [
      { id: 'jev', label: 'Jev rubric', key_present: true, calibrated: true, selectable: true },
      { id: 'cohere', label: 'Cohere', key_present: false, calibrated: false, selectable: true },
      { id: 'fused', label: 'Fused', key_present: true, calibrated: true, selectable: false },
    ],
  }),
}))

afterEach(cleanup)

describe('EnginePicker', () => {
  it('offers only choices the server would accept and reports the pick', () => {
    const onChange = vi.fn()
    render(<EnginePicker value={{}} onChange={onChange} />)
    fireEvent.click(screen.getByRole('button', { name: /decision model and reranker/i }))

    const reranker = screen.getByLabelText('Reranker')
    // cohere (no key) and fused (not on the admin list) are not offered.
    expect(Array.from((reranker as HTMLSelectElement).options).map((o) => o.value)).toEqual(['', 'jev'])

    fireEvent.change(screen.getByLabelText('Decision model'), { target: { value: 'google/gemini-decision-1' } })
    expect(onChange).toHaveBeenCalledWith({ decisionModel: 'google/gemini-decision-1' })
  })
})
