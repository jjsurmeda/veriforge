import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { FeedbackIn, MessageOut } from '../../../generated/types.gen'
import { MessageList } from './MessageList'

afterEach(cleanup)

function makeAssistantMessage(overrides: Partial<MessageOut> = {}): MessageOut {
  return {
    id: 'msg-1',
    chat_id: 'chat-1',
    role: 'assistant',
    content: 'The warranty period is two years.',
    status: 'complete',
    created_at: '2026-11-29T00:00:00Z',
    citations: [],
    feedback: null,
    ...overrides,
  }
}

describe('MessageList feedback controls', () => {
  it('saves thumbs-up immediately and toggles off on second click', () => {
    const onFeedbackSubmit = vi.fn(async (_id: string, _body: FeedbackIn) => {})
    const onFeedbackClear = vi.fn(async (_id: string) => {})

    const { rerender } = render(
      <MessageList
        messages={[makeAssistantMessage()]}
        live={undefined}
        onFeedbackSubmit={onFeedbackSubmit}
        onFeedbackClear={onFeedbackClear}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Helpful' }))
    expect(onFeedbackSubmit).toHaveBeenCalledWith('msg-1', { rating: 'up' })

    rerender(
      <MessageList
        messages={[
          makeAssistantMessage({
            feedback: { rating: 'up', reason: null, comment: null, updated_at: '2026-11-29T00:00:01Z' },
          }),
        ]}
        live={undefined}
        onFeedbackSubmit={onFeedbackSubmit}
        onFeedbackClear={onFeedbackClear}
      />,
    )

    const likedButton = screen.getByRole('button', { name: 'Helpful' })
    expect(likedButton.querySelector('svg')?.getAttribute('fill')).toBe('currentColor')
    fireEvent.click(likedButton)
    expect(onFeedbackClear).toHaveBeenCalledWith('msg-1')
  })

  it('saves dislike immediately, opens inline tray, and submits reason + comment', async () => {
    const onFeedbackSubmit = vi.fn(async (_id: string, _body: FeedbackIn) => {})
    const onFeedbackClear = vi.fn(async (_id: string) => {})

    render(
      <MessageList
        messages={[makeAssistantMessage()]}
        live={undefined}
        onFeedbackSubmit={onFeedbackSubmit}
        onFeedbackClear={onFeedbackClear}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Not helpful' }))
    expect(onFeedbackSubmit).toHaveBeenCalledWith('msg-1', { rating: 'down' })
    expect(screen.getByRole('region', { name: 'Dislike feedback' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Should have answered' })).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Bad citations' }))
    fireEvent.change(screen.getByLabelText('Feedback comment'), {
      target: { value: 'Citation 1 points to the wrong page.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Submit' }))

    expect(onFeedbackSubmit).toHaveBeenLastCalledWith('msg-1', {
      rating: 'down',
      reason: 'bad_citations',
      comment: 'Citation 1 points to the wrong page.',
    })
  })

  it('shows the abstention reason chip on abstained messages and hides thumbs on failed ones', () => {
    const onFeedbackSubmit = vi.fn(async () => {})
    render(
      <MessageList
        messages={[
          makeAssistantMessage({ id: 'msg-abstain', status: 'abstained' }),
          makeAssistantMessage({ id: 'msg-failed', status: 'failed' }),
        ]}
        live={undefined}
        onFeedbackSubmit={onFeedbackSubmit}
      />,
    )

    const dislikeButtons = screen.getAllByRole('button', { name: 'Not helpful' })
    expect(dislikeButtons).toHaveLength(1)

    fireEvent.click(dislikeButtons[0])
    expect(screen.getByRole('button', { name: 'Should have answered' })).toBeTruthy()
  })

  it('shows faithful — when a completed answer has null faithfulness', () => {
    render(
      <MessageList
        messages={[
          makeAssistantMessage({
            status: 'complete',
            metrics: { faithfulness: null, latency_ms: { generate: 1200 } },
          }),
        ]}
        live={undefined}
      />,
    )

    expect(screen.getByTitle('No verifiable claims were extracted for this answer')).toBeTruthy()
  })
})
