import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { KeyRound, RefreshCw, Save, Trash2, X } from 'lucide-react'
import { useState } from 'react'

import {
  deleteIntegrationAdminIntegrationsServiceNameDelete,
  integrationsAdminIntegrationsGet,
  upsertIntegrationAdminIntegrationsServiceNamePut,
} from '../../generated/sdk.gen'
import type { IntegrationCredentialOut } from '../../generated/types.gen'
import { unwrap } from '../../lib/api'

const inputClass =
  'h-9 min-w-0 rounded-lg border border-border bg-surface px-2.5 text-xs text-fg transition-[border-color,background-color] duration-150 hover:border-border-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring disabled:cursor-not-allowed disabled:opacity-50'
const buttonClass =
  'pressable inline-flex min-h-9 items-center justify-center gap-1.5 rounded-lg border border-border bg-raised px-2.5 text-xs font-medium text-fg hover:bg-raised-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring disabled:cursor-not-allowed disabled:opacity-50'

function SourceBadge({ source }: { source: IntegrationCredentialOut['source'] }) {
  if (source === 'db') {
    return (
      <span className="inline-flex items-center rounded-md border border-accent-border bg-accent-soft px-1.5 py-0.5 text-2xs font-medium text-fg">
        Encrypted in DB
      </span>
    )
  }
  if (source === 'env') {
    return (
      <span className="inline-flex items-center rounded-md border border-border bg-raised px-1.5 py-0.5 text-2xs font-medium text-fg-muted">
        From env
      </span>
    )
  }
  return (
    <span className="inline-flex items-center rounded-md border border-border/60 px-1.5 py-0.5 text-2xs text-fg-muted">
      Not configured
    </span>
  )
}

export function IntegrationsPanel({ onNotice }: { onNotice: (message: string) => void }) {
  const client = useQueryClient()
  const [editing, setEditing] = useState<string | null>(null)
  const [draftKey, setDraftKey] = useState('')
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const integrations = useQuery({
    queryKey: ['admin', 'integrations'],
    queryFn: async () => unwrap(await integrationsAdminIntegrationsGet()),
  })

  const saveKey = useMutation({
    mutationFn: async ({ service, apiKey }: { service: string; apiKey: string }) => {
      const { data, error } = await upsertIntegrationAdminIntegrationsServiceNamePut({
        path: { service_name: service },
        body: { api_key: apiKey },
      })
      if (error) throw error
      return data
    },
    onSuccess: (saved) => {
      setEditing(null)
      setDraftKey('')
      setErrorMsg(null)
      onNotice(`${saved?.label ?? 'Integration'} API key saved (encrypted in DB).`)
      void client.invalidateQueries({ queryKey: ['admin', 'integrations'] })
      void client.invalidateQueries({ queryKey: ['rerankers'] })
      void client.invalidateQueries({ queryKey: ['admin', 'audit'] })
    },
    onError: (err: unknown) => {
      const msg =
        typeof err === 'object' && err !== null && 'message' in err
          ? String((err as { message: unknown }).message)
          : 'Could not save API key.'
      setErrorMsg(msg)
    },
  })

  const clearKey = useMutation({
    mutationFn: async (service: string) => {
      const { data, error } = await deleteIntegrationAdminIntegrationsServiceNameDelete({
        path: { service_name: service },
      })
      if (error) throw error
      return data
    },
    onSuccess: (cleared) => {
      setErrorMsg(null)
      onNotice(
        cleared?.source === 'env'
          ? `${cleared.label} DB override cleared (falling back to ${cleared.env_var}).`
          : `${cleared?.label ?? 'Integration'} DB key removed.`,
      )
      void client.invalidateQueries({ queryKey: ['admin', 'integrations'] })
      void client.invalidateQueries({ queryKey: ['rerankers'] })
      void client.invalidateQueries({ queryKey: ['admin', 'audit'] })
    },
  })

  if (integrations.isError) {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-border/30 bg-raised px-3 py-2 text-sm text-danger">
        <span>Integration credentials could not be loaded.</span>
        <button
          type="button"
          className={buttonClass}
          disabled={integrations.isFetching}
          onClick={() => void integrations.refetch()}
        >
          <RefreshCw size={13} aria-hidden="true" />
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <p className="text-xs text-fg-muted">
        Keys stored here are Fernet-encrypted in Postgres and take precedence over environment variables without restarting the server.
      </p>
      {errorMsg && (
        <p role="alert" className="rounded-lg border border-border/30 bg-raised px-3 py-2 text-xs text-danger">
          {errorMsg}
        </p>
      )}
      <div className="divide-y divide-border/70 rounded-lg border border-border/70">
        {(integrations.data ?? []).map((item) => {
          const isEditing = editing === item.service
          return (
            <div key={item.service} className="px-3.5 py-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-fg">{item.label}</span>
                    <span className="rounded border border-border/70 px-1.5 py-0.5 font-mono text-2xs text-fg-muted">
                      {item.category === 'rerank' ? 'rerank' : 'web search'}
                    </span>
                    <SourceBadge source={item.source} />
                  </div>
                  <p className="mt-0.5 text-xs text-fg-muted">
                    {item.description}{' '}
                    <span className="font-mono text-2xs">({item.env_var})</span>
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {!isEditing && (
                    <button
                      type="button"
                      className={buttonClass}
                      onClick={() => {
                        setEditing(item.service)
                        setDraftKey('')
                        setErrorMsg(null)
                      }}
                    >
                      <KeyRound size={13} aria-hidden="true" />
                      {item.source === 'db' ? 'Rotate key' : 'Set key'}
                    </button>
                  )}
                  {item.source === 'db' && (
                    <button
                      type="button"
                      className={buttonClass}
                      disabled={clearKey.isPending}
                      onClick={() => clearKey.mutate(item.service)}
                    >
                      <Trash2 size={13} aria-hidden="true" />
                      Clear
                    </button>
                  )}
                </div>
              </div>
              {isEditing && (
                <form
                  className="mt-3 flex flex-wrap items-center gap-2 border-t border-border/50 pt-3"
                  onSubmit={(e) => {
                    e.preventDefault()
                    if (!draftKey.trim()) return
                    saveKey.mutate({ service: item.service, apiKey: draftKey.trim() })
                  }}
                >
                  <input
                    aria-label={`${item.label} API key`}
                    className={`${inputClass} flex-1`}
                    type="password"
                    autoComplete="off"
                    placeholder={`Enter ${item.label} API key`}
                    value={draftKey}
                    onChange={(e) => setDraftKey(e.target.value)}
                  />
                  <button
                    type="submit"
                    className={buttonClass}
                    disabled={saveKey.isPending || !draftKey.trim()}
                  >
                    <Save size={13} aria-hidden="true" />
                    Save key
                  </button>
                  <button
                    type="button"
                    className={buttonClass}
                    onClick={() => {
                      setEditing(null)
                      setDraftKey('')
                      setErrorMsg(null)
                    }}
                  >
                    <X size={13} aria-hidden="true" />
                    Cancel
                  </button>
                </form>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
