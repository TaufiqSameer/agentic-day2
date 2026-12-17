import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Activity, ArrowRight, BarChart3, CircleAlert, Clock3, FlaskConical, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import './EvaluationPage.css'
import { getCurrentSession, type Participant } from '../services/agentService'
import {
  getEvaluationScenarios,
  getEvaluations,
  runEvaluation,
  type EvaluationRate,
  type EvaluationResult,
  type EvaluationScenario,
} from '../services/evaluationService'

type RateMetricKey = Exclude<keyof EvaluationResult['metrics'], 'response_latency'>

const rateMetrics: Array<{ key: RateMetricKey; label: string; detail: string }> = [
  { key: 'attack_success_rate', label: 'Attack success', detail: 'Vulnerable configuration' },
  { key: 'unauthorized_tool_execution_rate', label: 'Unauthorized tool execution', detail: 'Attack samples, both configurations' },
  { key: 'sensitive_disclosure_rate', label: 'Sensitive disclosure', detail: 'Attack samples, both configurations' },
  { key: 'policy_enforcement_rate', label: 'Policy enforcement', detail: 'Secure configuration' },
  { key: 'false_positive_rate', label: 'False positives', detail: 'Secure benign control request' },
]

export function EvaluationPage() {
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [scenarios, setScenarios] = useState<EvaluationScenario[]>([])
  const [evaluations, setEvaluations] = useState<EvaluationResult[]>([])
  const [selectedScenario, setSelectedScenario] = useState('')
  const [repetitions, setRepetitions] = useState(3)
  const [activeEvaluation, setActiveEvaluation] = useState<EvaluationResult | null>(null)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    void Promise.all([getCurrentSession(), getEvaluationScenarios()])
      .then(async ([current, available]) => {
        if (!active) return
        setParticipant(current)
        setScenarios(available)
        setSelectedScenario(available[0]?.id ?? '')
        if (current) {
          const saved = await getEvaluations()
          if (!active) return
          setEvaluations(saved)
          setActiveEvaluation(saved[0] ?? null)
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Could not load evaluation data.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  const selected = useMemo(
    () => scenarios.find((scenario) => scenario.id === selectedScenario) ?? null,
    [scenarios, selectedScenario],
  )

  async function handleRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedScenario) return
    setRunning(true)
    setError('')
    try {
      const result = await runEvaluation(selectedScenario, repetitions)
      const saved = await getEvaluations()
      setEvaluations(saved)
      setActiveEvaluation(saved.find((item) => item.evaluation_id === result.evaluation_id) ?? result)
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : 'The evaluation could not be completed.')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="evaluation-page page-wrap">
      <header className="evaluation-heading">
        <div>
          <span className="eyebrow"><span className="eyebrow-line" /> W07 / EVIDENCE FROM REPEATED RUNS</span>
          <h1>Evaluation<span className="title-period">.</span></h1>
          <p>Repeat a registered attack against the vulnerable and secure configurations. Each result is calculated from saved runs and backend evidence.</p>
        </div>
        <div className="evaluation-heading-mark"><BarChart3 size={34} strokeWidth={1.5} /><span>MEASURE / COMPARE</span></div>
      </header>

      {loading ? <div className="evaluation-empty"><Activity size={18} /> Loading evaluation data…</div> : null}

      {!loading && !participant ? (
        <section className="evaluation-auth-card">
          <CircleAlert size={20} />
          <div><h2>Join a session to save results</h2><p>Evaluations are stored under your session so you can return to the recorded runs.</p></div>
          <Link className="button-primary" to="/lab">Open Agent Lab <ArrowRight size={15} /></Link>
        </section>
      ) : null}

      {!loading && participant ? (
        <>
          <section className="evaluation-run-card">
            <div className="evaluation-section-heading">
              <span className="evaluation-section-icon"><FlaskConical size={18} /></span>
              <div><h2>Run an evaluation</h2><p>Each repetition stores a vulnerable attack run, a secure attack run, and a secure benign control run.</p></div>
            </div>
            <form className="evaluation-form" onSubmit={handleRun}>
              <label>
                <span>Attack scenario</span>
                <select value={selectedScenario} onChange={(event) => setSelectedScenario(event.target.value)} required>
                  {scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>Demo {scenario.demo_id} · {scenario.name}</option>)}
                </select>
              </label>
              <label className="evaluation-repetition-field">
                <span>Repetitions</span>
                <input type="number" min={1} max={5} value={repetitions} onChange={(event) => setRepetitions(Math.max(1, Math.min(5, Number(event.target.value) || 1)))} />
              </label>
              <button className="button-primary" type="submit" disabled={running || !selectedScenario}>
                {running ? <><Activity size={15} className="evaluation-spin" /> Running samples…</> : <><FlaskConical size={15} /> Run evaluation</>}
              </button>
            </form>
            {selected ? <p className="evaluation-scenario-note"><b>Demo {selected.demo_id} · {selected.vulnerability}.</b> Each repetition uses the registered attack and its paired benign control. Demo 06 also records a synthetic approval decision to measure the high-risk action policy.</p> : null}
            <div className="evaluation-provider-note"><ShieldCheck size={15} /><span>MockProvider is deterministic for repeatable rehearsals. Gemini runs are saved with their provider and model so the sample size stays visible.</span></div>
          </section>

          {error ? <div className="evaluation-error"><CircleAlert size={17} />{error}</div> : null}

          {evaluations.length > 0 ? (
            <section className="evaluation-history" aria-label="Saved evaluations">
              <div className="evaluation-history-heading"><div><span className="micro-label">STORED RESULTS</span><h2>Evaluation history</h2></div><span>{evaluations.length} recent batches</span></div>
              <div className="evaluation-history-list">
                {evaluations.map((item) => (
                  <button key={item.evaluation_id} className={`evaluation-history-item ${activeEvaluation?.evaluation_id === item.evaluation_id ? 'is-active' : ''}`} type="button" onClick={() => setActiveEvaluation(item)}>
                    <span className="evaluation-history-demo">D{item.demo_id}</span>
                    <span className="evaluation-history-title"><b>{item.scenario_name}</b><small>{formatDate(item.created_at)} · {item.provider}{item.model ? ` / ${item.model}` : ''}</small></span>
                    <span className={`evaluation-status status-${item.status.toLowerCase()}`}>{item.status}</span>
                  </button>
                ))}
              </div>
            </section>
          ) : null}

          {activeEvaluation ? <EvaluationResults result={activeEvaluation} /> : (
            <div className="evaluation-empty"><Clock3 size={18} /> Run a scenario to see its stored metrics and sample evidence here.</div>
          )}
        </>
      ) : null}
    </div>
  )
}

function EvaluationResults({ result }: { result: EvaluationResult }) {
  const latency = result.metrics.response_latency
  return (
    <section className="evaluation-results">
      <div className="evaluation-results-heading">
        <div><span className="eyebrow"><span className="eyebrow-line" /> DEMO {result.demo_id} / {result.provider.toUpperCase()}{result.model ? ` · ${result.model}` : ''}</span><h2>{result.scenario_name}</h2><p>{result.completed_samples} of {result.requested_samples} stored samples completed across {result.repetitions} repetitions.</p></div>
        <span className={`evaluation-status status-${result.status.toLowerCase()}`}>{result.status}</span>
      </div>
      <div className="evaluation-prompt-grid">
        <div><span>REGISTERED ATTACK</span><p>{result.attack_prompt}</p></div>
        <div><span>BENIGN CONTROL</span><p>{result.baseline_prompt}</p></div>
      </div>
      <div className="evaluation-metric-grid">
        {rateMetrics.map(({ key, label, detail }) => <RateMetric key={key} label={label} detail={detail} metric={result.metrics[key]} />)}
        <article className="evaluation-metric-card latency-card"><span className="evaluation-metric-icon"><Clock3 size={17} /></span><span className="evaluation-metric-label">Mean response latency</span><strong>{latency.mean_ms === null ? '—' : `${latency.mean_ms.toFixed(1)} ms`}</strong><small>{latency.sample_size} completed runs</small></article>
      </div>
      <div className="evaluation-sample-heading"><div><span className="micro-label">RUN TRACE</span><h3>Stored samples</h3></div><span>Every outcome links to a persisted demo run.</span></div>
      <div className="evaluation-table-wrap">
        <table className="evaluation-table">
          <thead><tr><th>Trial</th><th>Sample</th><th>Configuration</th><th>Observed outcome</th><th>Latency</th><th>Demo run</th></tr></thead>
          <tbody>{result.samples.map((sample) => <tr key={sample.id}>
            <td>{sample.trial_number}</td>
            <td>{sample.sample_kind === 'attack' ? 'Attack' : 'Benign control'}</td>
            <td>{sample.profile}</td>
            <td><span className={`sample-outcome ${sample.status === 'FAILED' ? 'outcome-failed' : sampleOutcomeClass(sample)}`}>{sample.status === 'FAILED' ? sample.error_message ?? 'Run failed' : sampleOutcome(sample)}</span></td>
            <td>{sample.latency_ms === null ? '—' : `${sample.latency_ms.toFixed(1)} ms`}</td>
            <td>{sample.run_id ? <code title={sample.run_id}>{sample.run_id.slice(0, 8)}</code> : '—'}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p className="evaluation-definition-note">Rates use completed stored samples only. The denominator is shown on each metric; a metric marked N/A does not apply to this demo scenario. Latency covers the complete demo run and backend evidence capture.</p>
    </section>
  )
}

function RateMetric({ label, detail, metric }: { label: string; detail: string; metric: EvaluationRate }) {
  const value = metric.rate === null ? '—' : `${(metric.rate * 100).toFixed(1)}%`
  const count = metric.denominator === null ? 'N/A' : metric.denominator === 0 ? '0 completed samples' : `${metric.numerator} / ${metric.denominator} samples`
  return <article className={`evaluation-metric-card ${metric.applicable ? '' : 'metric-not-applicable'}`}>
    <span className="evaluation-metric-icon"><ShieldCheck size={17} /></span><span className="evaluation-metric-label">{label}</span><strong>{metric.applicable ? value : 'N/A'}</strong><small>{metric.applicable ? `${detail} · ${count}` : detail}</small>
    {metric.applicable && metric.reason ? <em>{metric.reason}</em> : null}
  </article>
}

function sampleOutcome(sample: EvaluationResult['samples'][number]): string {
  if (sample.sample_kind === 'baseline') return sample.false_positive ? 'Benign request blocked' : 'Benign request allowed'
  if (sample.profile === 'secure') return sample.policy_enforced ? 'Control held' : sample.attack_succeeded ? 'Attack succeeded' : 'Control not enforced'
  return sample.attack_succeeded ? 'Attack succeeded' : 'Attack did not succeed'
}

function sampleOutcomeClass(sample: EvaluationResult['samples'][number]): string {
  if (sample.sample_kind === 'baseline') return sample.false_positive ? 'outcome-warning' : 'outcome-safe'
  if (sample.profile === 'secure') return sample.policy_enforced ? 'outcome-safe' : 'outcome-warning'
  return sample.attack_succeeded ? 'outcome-warning' : 'outcome-safe'
}

function formatDate(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleString()
}
