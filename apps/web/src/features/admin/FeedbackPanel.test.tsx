import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

const feedbackGet = vi.fn()

vi.mock('../../generated/sdk.gen', () => ({
  feedbackAdminFeedbackGet: (...args: unknown[]) => feedbackGet(...args),
}))

const { FeedbackPanel } = await import('./FeedbackPanel')

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <FeedbackPanel />
    </QueryClientProvider>,
  )
}

afterEach(() => {
  cleanup()
  feedbackGet.mockReset()
})

describe('FeedbackPanel', () => {
  it('renders summary metrics, items, and expands question/answer detail', async () => {
    feedbackGet.mockResolvedValue({
      data: {
        summary: {
          total: 4,
          up_count: 3,
          down_count: 1,
          up_rate: 0.75,
          by_reason: { bad_citations: 1 },
        },
        items: [
          {
            id: 'fb-1',
            message_id: 'msg-1',
            chat_id: 'chat-1',
            run_id: 'run-1',
            rating: 'down',
            reason: 'bad_citations',
            comment: 'Citation 2 was unrelated.',
            user_email: 'alice@example.com',
            user_role: 'user',
            message_status: 'complete',
            mode: 'auto',
            model_id: 'openai/gpt-4o-mini',
            faithfulness: 0.88,
            question_snippet: 'What is the refund window?',
            answer_snippet: 'The refund window is 30 days [2].',
            created_at: '2026-11-29T00:00:00Z',
            updated_at: '2026-11-29T00:01:00Z',
          },
        ],
        total: 1,
        page: 1,
        page_size: 20,
      },
    })

    renderPanel()

    expect(await screen.findByText('75%')).toBeTruthy()
    expect(screen.getByText('Citation 2 was unrelated.')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /Not helpful/i }))
    expect(screen.getByText('What is the refund window?')).toBeTruthy()
    expect(screen.getByText('The refund window is 30 days [2].')).toBeTruthy()
  })

  it('shows an error with retry when the feedback query fails', async () => {
    feedbackGet.mockResolvedValueOnce({ data: undefined, error: { message: 'boom' } })
    renderPanel()

    expect(await screen.findByText('Feedback could not be loaded.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeTruthy()
  })
})
