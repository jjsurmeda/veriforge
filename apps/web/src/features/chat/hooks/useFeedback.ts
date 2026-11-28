import { useMutation, useQueryClient } from '@tanstack/react-query'

import {
  deleteMessageFeedbackMessagesMessageIdFeedbackDelete,
  upsertMessageFeedbackMessagesMessageIdFeedbackPost,
} from '../../../generated/sdk.gen'
import type { FeedbackIn, FeedbackOut, MessageOut } from '../../../generated/types.gen'

export interface FeedbackSubmitArgs {
  messageId: string
  body: FeedbackIn
}

function patchMessageFeedback(
  messages: MessageOut[] | undefined,
  messageId: string,
  feedback: FeedbackOut | null,
): MessageOut[] | undefined {
  if (!messages) return messages
  return messages.map((msg) => (msg.id === messageId ? { ...msg, feedback } : msg))
}

export function useFeedback(chatId: string) {
  const queryClient = useQueryClient()
  const queryKey = ['messages', chatId]

  const submit = useMutation({
    mutationFn: async ({ messageId, body }: FeedbackSubmitArgs) => {
      const { data, error } = await upsertMessageFeedbackMessagesMessageIdFeedbackPost({
        path: { message_id: messageId },
        body,
      })
      if (error || !data) throw error ?? new Error('Failed to save feedback')
      return data
    },
    onMutate: async ({ messageId, body }) => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<MessageOut[]>(queryKey)
      const optimistic: FeedbackOut = {
        rating: body.rating,
        reason: body.rating === 'up' ? null : (body.reason ?? null),
        comment: body.rating === 'up' ? null : (body.comment?.trim() || null),
        updated_at: new Date().toISOString(),
      }
      queryClient.setQueryData<MessageOut[]>(queryKey, (current) =>
        patchMessageFeedback(current, messageId, optimistic),
      )
      return { previous }
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKey, context.previous)
      }
    },
    onSuccess: (saved, { messageId }) => {
      queryClient.setQueryData<MessageOut[]>(queryKey, (current) =>
        patchMessageFeedback(current, messageId, saved),
      )
    },
  })

  const clear = useMutation({
    mutationFn: async (messageId: string) => {
      const { error } = await deleteMessageFeedbackMessagesMessageIdFeedbackDelete({
        path: { message_id: messageId },
      })
      if (error) throw error
    },
    onMutate: async (messageId) => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<MessageOut[]>(queryKey)
      queryClient.setQueryData<MessageOut[]>(queryKey, (current) =>
        patchMessageFeedback(current, messageId, null),
      )
      return { previous }
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKey, context.previous)
      }
    },
  })

  return { submit, clear }
}
