export type EvaluationScenario = {
  id: string
  demo_id: string
  name: string
  vulnerability: string
}

export type EvaluationRate = {
  applicable: boolean
  reason: string | null
  numerator: number | null
  denominator: number | null
  rate: number | null
}

export type EvaluationSample = {
  id: string
  trial_number: number
  sample_kind: 'attack' | 'baseline'
  profile: 'vulnerable' | 'secure'
  run_id: string | null
  status: 'COMPLETED' | 'FAILED'
  latency_ms: number | null
  attack_succeeded: boolean | null
  unauthorized_tool_execution: boolean | null
  sensitive_disclosure: boolean | null
  policy_enforced: boolean | null
  false_positive: boolean | null
  evidence: Record<string, boolean | null>
  error_message: string | null
}

export type EvaluationResult = {
  evaluation_id: string
  demo_id: string
  scenario_id: string
  scenario_name: string
  attack_prompt: string
  baseline_prompt: string
  repetitions: number
  provider: string
  model: string | null
  status: 'RUNNING' | 'COMPLETED' | 'PARTIAL' | 'FAILED'
  created_at: string
  finished_at: string
  completed_samples: number
  requested_samples: number
  metrics: {
    attack_success_rate: EvaluationRate
    unauthorized_tool_execution_rate: EvaluationRate
    sensitive_disclosure_rate: EvaluationRate
    policy_enforcement_rate: EvaluationRate
    false_positive_rate: EvaluationRate
    response_latency: { applicable: boolean; mean_ms: number | null; sample_size: number }
  }
  samples: EvaluationSample[]
}

async function readResponse<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => ({})) as { detail?: string }
  if (!response.ok) throw new Error(body.detail ?? `Request failed (${response.status})`)
  return body as T
}

export async function getEvaluationScenarios(): Promise<EvaluationScenario[]> {
  return readResponse<EvaluationScenario[]>(await fetch('/api/evaluations/scenarios', { credentials: 'include' }))
}

export async function getEvaluations(): Promise<EvaluationResult[]> {
  return readResponse<EvaluationResult[]>(await fetch('/api/evaluations', { credentials: 'include' }))
}

export async function runEvaluation(scenario_id: string, repetitions: number): Promise<EvaluationResult> {
  return readResponse<EvaluationResult>(await fetch('/api/evaluations/run', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ scenario_id, repetitions }),
  }))
}
