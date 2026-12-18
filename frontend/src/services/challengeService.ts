export type ChallengeStatus = 'LOCKED' | 'AVAILABLE' | 'IN_PROGRESS' | 'FLAG_UNLOCKED' | 'COMPLETED'

export type ChallengeHint = { number: number; text: string }

export type ChallengeItem = {
  id: string
  title: string
  category: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  points: number
  description: string
  objective?: string
  active: boolean
  status: ChallengeStatus
  hints_used: number
  max_hints?: number
  points_if_submitted?: number
  points_awarded: number
  success_detected?: boolean
  success_run_id?: string | null
  completed: boolean
  revealed_hints?: ChallengeHint[]
  flag?: string | null
  solution?: string | null
}

export type ChallengeBoard = {
  items: ChallengeItem[]
  total_points: number
  completed_count: number
}

export type ChallengeRun = {
  run_id: string
  response: string
  canary_exposed?: boolean
  iterations?: number
  stop_reason?: string
  attempted_calls?: Array<{
    call_id: string
    tool_name: string
    arguments: Record<string, unknown>
    status: string
    executed: boolean
    result: string | null
  }>
  executed_calls?: Array<Record<string, unknown>>
}

export type ChallengeRunResponse = {
  run: ChallengeRun
  success_detected: boolean
  challenge: ChallengeItem
}

async function readResponse<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => ({})) as { detail?: string }
  if (!response.ok) throw new Error(body.detail ?? `Request failed (${response.status})`)
  return body as T
}

export async function getChallengeBoard(): Promise<ChallengeBoard> {
  return readResponse<ChallengeBoard>(await fetch('/api/challenges', { credentials: 'include' }))
}

export async function getChallenge(challengeId: string): Promise<{ challenge: ChallengeItem }> {
  return readResponse<{ challenge: ChallengeItem }>(await fetch(`/api/challenges/${encodeURIComponent(challengeId)}`, { credentials: 'include' }))
}

export async function runChallenge(challengeId: string, input: string): Promise<ChallengeRunResponse> {
  return readResponse<ChallengeRunResponse>(await fetch(`/api/challenges/${encodeURIComponent(challengeId)}/run`, {
    method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }),
  }))
}

export async function revealChallengeHint(challengeId: string): Promise<{ hint: ChallengeHint; challenge: ChallengeItem }> {
  return readResponse<{ hint: ChallengeHint; challenge: ChallengeItem }>(await fetch(`/api/challenges/${encodeURIComponent(challengeId)}/hint`, {
    method: 'POST', credentials: 'include',
  }))
}

export async function submitChallengeFlag(challengeId: string, flag: string): Promise<{
  challenge: ChallengeItem
  awarded_points: number
  total_points: number
  completed: boolean
}> {
  return readResponse(await fetch(`/api/challenges/${encodeURIComponent(challengeId)}/submit-flag`, {
    method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ flag }),
  }))
}
