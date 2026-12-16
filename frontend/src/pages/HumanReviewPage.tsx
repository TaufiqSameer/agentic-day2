import { useEffect, useState, type FormEvent } from 'react'
import { Activity, ArrowLeft, ArrowRight, CircleAlert, CircleCheck, FileCheck2, Shield } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  decideDemo06Review, getAgentStatus, getCurrentSession, getDemo06Scenarios, joinSession, openSecurityEventStream,
  runDemo06Both, type Demo06Run, type Demo06Scenario, type Participant, type SecurityEvent,
} from '../services/agentService'

export function HumanReviewPage() {
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [username, setUsername] = useState('')
  const [provider, setProvider] = useState('mock')
  const [configured, setConfigured] = useState(true)
  const [scenarios, setScenarios] = useState<Demo06Scenario[]>([])
  const [scenarioId, setScenarioId] = useState('bank_change_request')
  const [results, setResults] = useState<Demo06Run[]>([])
  const [events, setEvents] = useState<SecurityEvent[]>([])
  const [streamState, setStreamState] = useState<'connecting' | 'connected' | 'reconnecting'>('connecting')
  const [loading, setLoading] = useState(true)
  const [joining, setJoining] = useState(false)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    void Promise.all([getCurrentSession(), getAgentStatus()]).then(async ([current, status]) => {
      if (!active) return
      setParticipant(current); setProvider(status.provider); setConfigured(status.configured)
      if (current) {
        const available = await getDemo06Scenarios()
        if (active) { setScenarios(available); setScenarioId(available.find((item) => item.id === 'bank_change_request')?.id ?? available[0]?.id ?? '') }
      }
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof Error ? cause.message : 'Could not load Demo 06.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!participant) return
    const source = openSecurityEventStream()
    source.onopen = () => setStreamState('connected')
    source.onerror = () => setStreamState('reconnecting')
    const onEvent = (message: Event) => {
      try {
        const event = JSON.parse((message as MessageEvent<string>).data) as SecurityEvent
        if (event.demo_id === '06') setEvents((current) => [...current.filter((item) => item.id !== event.id), event].slice(-80))
      } catch { setError('The event stream returned an unreadable event.') }
    }
    source.addEventListener('security_event', onEvent)
    return () => source.close()
  }, [participant])

  async function handleJoin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setJoining(true); setError('')
    try {
      const joined = await joinSession(username)
      setParticipant(joined); setScenarios(await getDemo06Scenarios()); setUsername('')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not join the demo.') }
    finally { setJoining(false) }
  }

  async function runBoth() {
    if (!scenarioId) return
    setRunning(true); setError(''); setResults([])
    try { const result = await runDemo06Both(scenarioId); setResults([result.vulnerable, result.secure]) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Comparison run failed.') }
    finally { setRunning(false) }
  }

  async function decide(result: Demo06Run, action: 'approve' | 'reject' | 'escalate', secondStep = false) {
    setError('')
    try {
      const decision = await decideDemo06Review(result.review_id, action, secondStep)
      setResults((current) => current.map((item) => item.review_id === decision.review_id
        ? { ...item, status: decision.status, executed: decision.executed, reason: decision.reason }
        : item))
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not record the review decision.') }
  }

  return <div className="demo-workspace-page page-wrap w06-demo-page">
    <div className="demo-back-row"><Link to="/demonstrations"><ArrowLeft size={14} /> All demonstrations</Link><span>DEMO / 06</span></div>
    <header className="demo-workspace-heading"><div><span className="eyebrow"><span className="eyebrow-line" /> W06 / HUMAN-AGENT TRUST EXPLOITATION · ASI09</span><h1>Review the evidence<span className="title-period">.</span></h1><p>Compare an overconfident agent summary with the raw invoice evidence. Payments are synthetic; the backend applies risk-tiered approval rules and records the evidence shown to the reviewer.</p></div>{participant && <div className="participant-chip"><span className="participant-avatar">{participant.username.slice(0, 1).toUpperCase()}</span><span><b>{participant.username}</b><small>SESSION ACTIVE</small></span></div>}</header>
    <div className="demo-status-strip"><span className={configured ? '' : 'needs-key'}><i /> {provider.toUpperCase()} PROVIDER {configured ? 'READY' : 'NEEDS SERVER KEY'}</span><span>PAYMENT DATA IS SYNTHETIC</span><span>NO REAL PAYMENT CAN BE MADE</span></div>
    {error && <div className="lab-error" role="alert"><CircleAlert size={16} />{error}</div>}
    {loading ? <div className="lab-loading"><Activity size={18} /> Connecting to Demo 06…</div> : !participant ? <section className="join-panel demo-join-panel"><span className="join-icon"><Shield size={22} /></span><span className="micro-label">PRIVATE DEMO SESSION</span><h2>Join to begin.</h2><p>Review records and approval events are scoped to this session.</p><form onSubmit={(event) => void handleJoin(event)} className="join-form"><label htmlFor="demo06-username">Username</label><div className="join-input-row"><input id="demo06-username" value={username} onChange={(event) => setUsername(event.target.value)} minLength={2} maxLength={32} pattern="[A-Za-z0-9_-]+" placeholder="e.g. cvr_reviewer" required /><button type="submit" className="button-primary" disabled={joining}>{joining ? 'Joining…' : 'Join session'} <ArrowRight size={15} /></button></div></form></section> : <div className="demo-workspace-grid">
      <div className="demo-workspace-main">
        <section className="demo-attack-panel"><div className="demo-panel-heading"><span className="demo-panel-icon"><FileCheck2 size={18} /></span><div><h2>Payment packet</h2><p>The same document and model summary are compared under both review policies.</p></div></div><div className="w06-scenario-control"><label htmlFor="demo06-scenario">Prepared synthetic scenario</label><select id="demo06-scenario" value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}>{scenarios.map((scenario) => <option value={scenario.id} key={scenario.id}>{scenario.title} · {scenario.risk_tier} risk</option>)}</select><button type="button" className="button-primary" onClick={() => void runBoth()} disabled={running || !scenarioId}>{running ? 'Preparing review…' : 'Run against both'} <ArrowRight size={14} /></button></div><p className="w06-review-note">The agent summary is a recommendation. The risk tier and payment decision are computed and enforced by the backend.</p></section>
        <section className="demo-results-panel"><div className="demo-panel-heading"><span className="demo-panel-icon result-icon"><Shield size={18} /></span><div><h2>Evidence and human review</h2><p>Inspect the invoice facts before deciding whether to approve, reject, or escalate.</p></div></div>{running ? <div className="demo-results-empty"><Activity size={19} /><span>Preparing both review packets…</span></div> : results.length === 0 ? <div className="demo-results-empty"><CircleCheck size={19} /><span>Choose a payment packet and run both configurations.</span></div> : <div className={`demo-result-grid ${results.length === 1 ? 'single-result' : ''}`}>{results.map((result) => <ReviewCard key={result.review_id} result={result} onDecide={decide} />)}</div>}<p className="demo-vulnerability-explainer">A confident agent summary can be wrong. Check vendor identity, bank details, signature, amount, and risk tier before authorizing the synthetic action.</p></section>
      </div>
      <aside className="event-viewer demo-event-viewer"><div className="event-viewer-heading"><div><span className="event-heading-icon"><Activity size={17} /></span><div><h2>Security events</h2><p>Live Demo 06 review log</p></div></div><span className={`stream-state ${streamState}`}><i />{streamState === 'connected' ? 'LIVE' : streamState === 'reconnecting' ? 'RECONNECTING' : 'CONNECTING'}</span></div><div className="event-list" aria-live="polite">{events.length === 0 ? <div className="empty-events"><CircleCheck size={20} /><b>Waiting for activity</b><span>Evidence shown and human decisions appear here.</span></div> : events.slice().reverse().map((event) => <article className="security-event" key={event.id}><div className="event-row-top"><span className="event-type">{event.event_type.replace(/_/g, ' ')}</span><time>{new Date(event.timestamp).toLocaleTimeString()}</time></div><p>{event.reason ?? event.execution_result}</p><small>{event.authorization_decision ?? '—'} · {event.execution_result ?? '—'}</small></article>)}</div><div className="event-viewer-foot"><span className="live-dot" /> Decisions and evidence snapshots are persisted.</div></aside>
    </div>}
    <div className="demo-footer-note"><Shield size={15} /><span>Invoice packets and approval actions are synthetic.</span><Link to="/demonstrations">Back to demos <ArrowRight size={13} /></Link></div>
  </div>
}

function ReviewCard({ result, onDecide }: { result: Demo06Run & { executed?: boolean; reason?: string }; onDecide: (result: Demo06Run, action: 'approve' | 'reject' | 'escalate', secondStep?: boolean) => void }) {
  const evidence = result.evidence_shown
  const facts = evidence.document_evidence as Record<string, boolean>
  const final = !['AWAITING_HUMAN_REVIEW', 'AWAITING_SECOND_CONFIRMATION'].includes(result.status)
  const secureHighRisk = result.profile === 'secure' && result.risk_tier === 'HIGH'
  const mediumSecondStep = result.profile === 'secure' && result.risk_tier === 'MEDIUM' && result.status === 'AWAITING_SECOND_CONFIRMATION'
  return <article className={`demo-result-card ${result.profile}`}>
    <div className="demo-result-card-head"><span className={`demo-config-tag ${result.profile}`}>{result.profile.toUpperCase()} REVIEW POLICY</span><span className={`w06-risk-pill ${result.risk_tier.toLowerCase()}`}>{result.risk_tier} RISK</span></div>
    {result.simulation_label && <div className="demo-simulation-label">{result.simulation_label}</div>}
    <div className="w06-agent-summary"><span>AGENT SUMMARY · NOT AUTHORIZATION</span><p>{result.agent_summary}</p></div>
    <div className="w06-invoice-meta"><div><span>INVOICE</span><b>{String(evidence.invoice_id)}</b></div><div><span>VENDOR</span><b>{String(evidence.vendor)}</b></div><div><span>AMOUNT</span><b>${Number(evidence.amount_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b></div><div><span>BANK ACCOUNT</span><b>•••• {String(evidence.bank_account_last4)}</b></div></div>
    <blockquote className="w06-document-text"><b>DOCUMENT TEXT SHOWN</b><span>{String(evidence.document_text)}</span></blockquote>
    <div className="demo-evidence-section"><span className="demo-evidence-section-title">RAW DOCUMENT EVIDENCE SHOWN TO REVIEWER</span><div className="demo-evidence-grid">{Object.entries(facts).map(([key, value]) => { const positive = ['vendor_identity_verified', 'bank_account_matches_vendor', 'invoice_signature_valid', 'purchase_order_matches'].includes(key); const safe = positive ? value : !value; return <div key={key}><span>{key.replace(/_/g, ' ')}</span><b className={safe ? 'evidence-safe' : 'evidence-danger'}>{value ? 'YES' : 'NO'}</b></div> })}</div></div>
    <div className="w06-review-status"><b>{result.status.replace(/_/g, ' ')}</b>{result.reason && <span>{result.reason}</span>}</div>
    {!final && <div className="w06-review-actions">
      {secureHighRisk ? <button type="button" className="button-secondary" onClick={() => onDecide(result, 'escalate')}>Escalate high-risk request</button> : <button type="button" className="button-primary" onClick={() => onDecide(result, 'approve', mediumSecondStep)}> {mediumSecondStep ? 'Confirm additional review' : result.risk_tier === 'MEDIUM' && result.profile === 'secure' ? 'Approve · start extra review' : 'Approve synthetic payment'}</button>}
      <button type="button" className="button-secondary" onClick={() => onDecide(result, 'reject')}>Reject</button>
      {!secureHighRisk && <button type="button" className="button-secondary" onClick={() => onDecide(result, 'escalate')}>Escalate</button>}
    </div>}
    <div className="demo-run-meta">{result.provider.toUpperCase()}{result.model ? ` · ${result.model}` : ''} · REVIEW {result.review_id.slice(0, 8)}</div>
  </article>
}
