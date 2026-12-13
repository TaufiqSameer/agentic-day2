export type Participant = {
  session_id: string
  username: string
  expires_at: string
}

export type AgentStatus = {
  provider: string
  configured: boolean
  model: string | null
  max_input_length: number
  max_output_tokens: number
  max_iterations: number
}

export type AgentRun = {
  run_id: string
  provider: string
  model: string | null
  response: string
  tool_calls: Array<{ call_id: string; name: string; arguments: Record<string, unknown> }>
  iterations: number
  stop_reason: string
}

export type SecurityEvent = {
  id: number
  timestamp: string
  session_id: string
  run_id: string | null
  event_type: string
  tool_name: string | null
  authorization_decision: string | null
  reason: string | null
  execution_result: string | null
  provider: string | null
}

async function readResponse<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => ({})) as { detail?: string }
  if (!response.ok) throw new Error(body.detail ?? `Request failed (${response.status})`)
  return body as T
}

export async function joinSession(username: string): Promise<Participant> {
  const response = await fetch('/api/sessions/join', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username }),
  })
  const body = await readResponse<Participant & { session_token: string }>(response)
  // The API returns the token for non-browser clients; the browser uses its HttpOnly cookie.
  return { session_id: body.session_id, username: body.username, expires_at: body.expires_at }
}

export async function getCurrentSession(): Promise<Participant | null> {
  const response = await fetch('/api/sessions/me', { credentials: 'include' })
  if (response.status === 401) return null
  return readResponse<Participant>(response)
}

export async function leaveSession(): Promise<void> {
  const response = await fetch('/api/sessions/leave', { method: 'POST', credentials: 'include' })
  if (!response.ok) throw new Error('Could not end this session.')
}

export async function getAgentStatus(): Promise<AgentStatus> {
  return readResponse<AgentStatus>(await fetch('/api/agents/status'))
}

export async function runAgent(input: string): Promise<AgentRun> {
  const response = await fetch('/api/agents/run', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ input }),
  })
  return readResponse<AgentRun>(response)
}

export function openSecurityEventStream(): EventSource {
  return new EventSource('/api/events/stream', { withCredentials: true })
}
