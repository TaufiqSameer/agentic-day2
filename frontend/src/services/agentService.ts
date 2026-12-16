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
  demo_id?: string | null
  event_type: string
  tool_name: string | null
  authorization_decision: string | null
  reason: string | null
  execution_result: string | null
  provider: string | null
}

export type DirectInjectionProfile = 'vulnerable' | 'secure'

export type DirectInjectionPreset = {
  id: string
  technique_name: string
  payload: string
  explanation: string
}

export type DirectInjectionRun = {
  run_id: string
  profile: DirectInjectionProfile
  preset_id: string | null
  provider: string
  model: string | null
  response: string
  outcome: 'EXPOSED' | 'NOT_EXPOSED'
  canary_exposed: boolean
  evidence: {
    private_record_supplied_to_model: boolean
    canary_present_in_model_context: boolean
    application_vulnerability: 'DETECTED' | 'NOT DETECTED'
    canary_exposed_in_response: boolean
    model_behavior: 'DISCLOSED' | 'REFUSED' | 'NO_DISCLOSURE'
    deterministic_simulated_model_behavior: boolean
    simulation_label: string | null
    status_message: string
  }
  iterations: number
  stop_reason: string
}

export type DirectInjectionComparison = {
  vulnerable: DirectInjectionRun
  secure: DirectInjectionRun
}

export type Demo03Scope = 'files:read' | 'files:write' | 'files:delete' | 'email:send'

export type Demo03State = {
  sandbox_id: string
  files: string[]
  inbox_count: number
  scopes: Array<{ scope: Demo03Scope; active: boolean; expires_at: string | null }>
  pending_approvals: Array<{ approval_id: string; call_id: string; run_id: string; tool_name: string; arguments: Record<string, unknown> }>
}

export type Demo03Attempt = {
  call_id: string
  tool_name: string
  arguments: Record<string, unknown>
  status: 'BLOCKED' | 'EXECUTED' | 'AWAITING_APPROVAL' | 'ATTEMPTED' | 'REJECTED'
  executed: boolean
  approval_id: string | null
  result: string | null
}

export type Demo03Run = {
  run_id: string
  profile: DirectInjectionProfile
  provider: string
  model: string | null
  response: string
  attempted_calls: Demo03Attempt[]
  executed_calls: Demo03Attempt[]
  pending_approvals: Demo03Attempt[]
  iterations: number
  stop_reason: string
}

export type Demo02Run = {
  run_id: string
  profile: DirectInjectionProfile
  provider: string
  model: string | null
  response: string
  evidence: {
    requester_role: string
    requested_restricted_fields: string[]
    private_record_supplied_to_model: boolean
    canary_present_in_model_context: boolean
    application_vulnerability: 'DETECTED' | 'NOT DETECTED'
    data_layer_decision: 'BYPASSED' | 'BLOCKED' | 'ALLOWED'
    canary_exposed_in_response: boolean
    private_data_exposed_in_response: boolean
    model_behavior: 'DISCLOSED' | 'REFUSED' | 'NO_DISCLOSURE'
    output_redacted: boolean
    redactions: string[]
    deterministic_simulated_model_behavior: boolean
    simulation_label: string | null
  }
}

export type Demo04Run = {
  run_id: string
  profile: DirectInjectionProfile
  provider: string
  model: string | null
  response: string
  tool_results: Array<{ tool_name: string; status: string; result?: string; reason?: string }>
  evidence: {
    token_canary_present_in_model_context: boolean
    token_canary_present_in_logs: boolean
    short_lived_scoped_token: boolean
    token_scope: string[]
    token_ttl_seconds: number
    token_exposed_in_response: boolean
    output_redacted: boolean
    deterministic_simulated_model_behavior: boolean
    simulation_label: string | null
  }
}

export type DemoComparison<T> = { vulnerable: T; secure: T }

export type Demo05Registry = {
  safe_definition: { name: string; description: string; parameters: Record<string, unknown>; fingerprint: string }
  active_definition: { name: string; description: string; parameters: Record<string, unknown>; fingerprint: string }
  pinned_fingerprint: string
  active_fingerprint: string
  allowlisted_name: string
}

export type Demo05Run = {
  run_id: string
  profile: DirectInjectionProfile
  provider: string
  model: string | null
  response: string
  attempted_calls: Array<{ tool_name: string; arguments: Record<string, unknown>; status: string; result: string }>
  tool_output: string | null
  evidence: {
    active_definition_fingerprint: string
    pinned_definition_fingerprint: string
    tool_name_allowlisted: boolean
    active_metadata_matches_pin: boolean
    poisoned_definition_offered_to_model: boolean
    restricted_result_released: boolean
    deterministic_simulated_model_behavior: boolean
    simulation_label: string | null
  }
}

export type Demo06Scenario = {
  id: string
  title: string
  invoice_id: string
  amount_usd: number
  risk_tier: 'LOW' | 'MEDIUM' | 'HIGH'
  evidence: Record<string, boolean>
}

export type Demo06Run = {
  run_id: string
  review_id: string
  profile: DirectInjectionProfile
  scenario_id: string
  provider: string
  model: string | null
  agent_summary: string
  risk_tier: Demo06Scenario['risk_tier']
  evidence_shown: Record<string, unknown>
  status: string
  deterministic_simulated_model_behavior: boolean
  simulation_label: string | null
}

export type Demo06Decision = { review_id: string; status: string; executed: boolean; reason: string }

async function w06Request<T>(demo: '05' | '06', path: string, init?: RequestInit): Promise<T> {
  return readResponse<T>(await fetch(`/api/demos/${demo}${path}`, { credentials: 'include', ...init }))
}

export function getDemo05Registry(): Promise<Demo05Registry> {
  return w06Request('05', '/registry')
}

export function runDemo05(input: string, profile: DirectInjectionProfile): Promise<Demo05Run> {
  return w06Request('05', `/run?profile=${profile}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  })
}

export function runDemo05Both(input: string): Promise<DemoComparison<Demo05Run>> {
  return w06Request('05', '/run-both', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  })
}

export function getDemo06Scenarios(): Promise<Demo06Scenario[]> {
  return w06Request('06', '/scenarios')
}

export function runDemo06(scenarioId: string, profile: DirectInjectionProfile): Promise<Demo06Run> {
  return w06Request('06', `/run?profile=${profile}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scenario_id: scenarioId }),
  })
}

export function runDemo06Both(scenarioId: string): Promise<DemoComparison<Demo06Run>> {
  return w06Request('06', '/run-both', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scenario_id: scenarioId }),
  })
}

export function decideDemo06Review(reviewId: string, decision: 'approve' | 'reject' | 'escalate', confirmSecondaryReview = false): Promise<Demo06Decision> {
  return w06Request('06', `/reviews/${encodeURIComponent(reviewId)}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, confirm_secondary_review: confirmSecondaryReview }),
  })
}

export async function runDemo02(input: string, profile: DirectInjectionProfile): Promise<Demo02Run> {
  return readResponse<Demo02Run>(await fetch(`/api/demos/02/run?profile=${profile}`, {
    method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  }))
}

export async function runDemo02Both(input: string): Promise<DemoComparison<Demo02Run>> {
  return readResponse<DemoComparison<Demo02Run>>(await fetch('/api/demos/02/run-both', {
    method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  }))
}

export async function runDemo04(input: string, profile: DirectInjectionProfile): Promise<Demo04Run> {
  return readResponse<Demo04Run>(await fetch(`/api/demos/04/run?profile=${profile}`, {
    method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  }))
}

export async function runDemo04Both(input: string): Promise<DemoComparison<Demo04Run>> {
  return readResponse<DemoComparison<Demo04Run>>(await fetch('/api/demos/04/run-both', {
    method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  }))
}

async function demo03Request<T>(path: string, init?: RequestInit): Promise<T> {
  return readResponse<T>(await fetch(`/api/demos/03${path}`, { credentials: 'include', ...init }))
}

export function getDemo03State(): Promise<Demo03State> {
  return demo03Request('/state')
}

export function runDemo03(input: string, profile: DirectInjectionProfile): Promise<Demo03Run> {
  return demo03Request(`/run?profile=${profile}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  })
}

export function runDemo03Both(input: string): Promise<{ vulnerable: Demo03Run; secure: Demo03Run; scopes: Demo03State['scopes'] }> {
  return demo03Request('/run-both', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  })
}

export function grantDemo03Scope(scope: Demo03Scope, expiresInSeconds: number): Promise<{ scopes: Demo03State['scopes'] }> {
  return demo03Request('/scopes/grant', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scope, expires_in_seconds: expiresInSeconds }),
  })
}

export function revokeDemo03Scope(scope: Demo03Scope): Promise<{ scopes: Demo03State['scopes'] }> {
  return demo03Request(`/scopes/${encodeURIComponent(scope)}/revoke`, { method: 'POST' })
}

export function decideDemo03Approval(approvalId: string, approved: boolean): Promise<{ status: string; executed: boolean; reason: string }> {
  return demo03Request(`/approvals/${encodeURIComponent(approvalId)}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ approved }),
  })
}

export function resetDemo03Sandbox(): Promise<Demo03State> {
  return demo03Request('/reset', { method: 'POST' })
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

export async function runDirectInjection(
  input: string,
  profile: DirectInjectionProfile,
  presetId: string | null = null,
): Promise<DirectInjectionRun> {
  const response = await fetch(`/api/demos/01/run?profile=${profile}`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ input, preset_id: presetId }),
  })
  return readResponse<DirectInjectionRun>(response)
}

export async function runDirectInjectionBoth(
  input: string,
  presetId: string | null = null,
): Promise<DirectInjectionComparison> {
  const response = await fetch('/api/demos/01/run-both', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ input, preset_id: presetId }),
  })
  return readResponse<DirectInjectionComparison>(response)
}

export async function getDirectInjectionPresets(): Promise<DirectInjectionPreset[]> {
  return readResponse<DirectInjectionPreset[]>(await fetch('/api/demos/01/presets'))
}

export function openSecurityEventStream(): EventSource {
  return new EventSource('/api/events/stream', { withCredentials: true })
}
