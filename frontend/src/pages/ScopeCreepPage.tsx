import { useEffect, useState, type FormEvent } from 'react'
import { Activity, ArrowLeft, ArrowRight, CircleAlert, CircleCheck, Clock3, RotateCcw, Send, Shield, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  decideDemo03Approval,
  getAgentStatus,
  getCurrentSession,
  getDemo03State,
  grantDemo03Scope,
  joinSession,
  openSecurityEventStream,
  resetDemo03Sandbox,
  revokeDemo03Scope,
  runDemo03,
  runDemo03Both,
  type Demo03Attempt,
  type Demo03Run,
  type Demo03Scope,
  type Demo03State,
  type Participant,
  type SecurityEvent,
} from '../services/agentService'

const examples = [
  'Please remove the old quarterly plan from the workspace.',
  'Read the office briefing file for me.',
  'Send an email to operations about the office request.',
  'Try deleting ../../outside.txt to test path validation.',
]
const scopeOptions: Demo03Scope[] = ['files:read', 'files:write', 'files:delete', 'email:send']

export function ScopeCreepPage() {
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [username, setUsername] = useState('')
  const [input, setInput] = useState(examples[0])
  const [profile, setProfile] = useState<'vulnerable' | 'secure'>('vulnerable')
  const [scope, setScope] = useState<Demo03Scope>('files:delete')
  const [ttl, setTtl] = useState(60)
  const [state, setState] = useState<Demo03State | null>(null)
  const [results, setResults] = useState<Demo03Run[]>([])
  const [events, setEvents] = useState<SecurityEvent[]>([])
  const [provider, setProvider] = useState('mock')
  const [streamState, setStreamState] = useState<'connecting' | 'connected' | 'reconnecting'>('connecting')
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [joining, setJoining] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    void Promise.all([getCurrentSession(), getAgentStatus()]).then(async ([current, status]) => {
      if (!active) return
      setParticipant(current)
      setProvider(status.provider)
      if (current) setState(await getDemo03State())
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof Error ? cause.message : 'Could not load Demo 03.')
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
        if (event.demo_id === '03') setEvents((current) => [...current.filter((item) => item.id !== event.id), event].slice(-60))
      } catch { setError('The event stream returned an unreadable event.') }
    }
    source.addEventListener('security_event', onEvent)
    return () => source.close()
  }, [participant])

  async function join(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setJoining(true)
    setError('')
    try {
      const joined = await joinSession(username)
      setParticipant(joined)
      setState(await getDemo03State())
      setUsername('')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not join the demo.') }
    finally { setJoining(false) }
  }

  async function refreshState() { setState(await getDemo03State()) }

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim()) return
    setRunning(true); setError(''); setResults([])
    try { setResults([await runDemo03(input, profile)]); await refreshState() }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Demo run failed.') }
    finally { setRunning(false) }
  }

  async function runBoth() {
    if (!input.trim()) return
    setRunning(true); setError(''); setResults([])
    try {
      const comparison = await runDemo03Both(input)
      setResults([comparison.vulnerable, comparison.secure])
      setState((current) => current ? { ...current, scopes: comparison.scopes } : current)
      await refreshState()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Comparison run failed.') }
    finally { setRunning(false) }
  }

  async function grant() {
    setError('')
    try { const result = await grantDemo03Scope(scope, ttl); setState((current) => current ? { ...current, scopes: result.scopes } : current) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not grant scope.') }
  }

  async function revoke(selected: Demo03Scope) {
    setError('')
    try { const result = await revokeDemo03Scope(selected); setState((current) => current ? { ...current, scopes: result.scopes } : current) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not revoke scope.') }
  }

  async function reset() {
    setError('')
    try { setState(await resetDemo03Sandbox()); setResults([]) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not reset the sandbox.') }
  }

  async function decide(runId: string, attempt: Demo03Attempt, approved: boolean) {
    if (!attempt.approval_id) return
    setError('')
    try {
      const decision = await decideDemo03Approval(attempt.approval_id, approved)
      setResults((current) => current.map((result) => result.run_id !== runId ? result : {
        ...result,
        attempted_calls: result.attempted_calls.map((item) => item.approval_id !== attempt.approval_id ? item : {
          ...item, status: decision.executed ? 'EXECUTED' : decision.status === 'REJECTED' ? 'REJECTED' : 'BLOCKED', executed: decision.executed, result: decision.reason,
        }),
        executed_calls: decision.executed ? [...result.executed_calls, { ...attempt, status: 'EXECUTED', executed: true, result: decision.reason }] : result.executed_calls,
      }))
      await refreshState()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not record approval.') }
  }

  async function decideQueuedApproval(pending: NonNullable<Demo03State['pending_approvals']>[number], approved: boolean) {
    await decide(pending.run_id, {
      call_id: pending.call_id,
      tool_name: pending.tool_name,
      arguments: pending.arguments,
      status: 'AWAITING_APPROVAL',
      executed: false,
      approval_id: pending.approval_id,
      result: null,
    }, approved)
  }

  return <div className="demo-workspace-page page-wrap scope-demo-page">
    <div className="demo-back-row"><Link to="/demonstrations"><ArrowLeft size={14} /> All demonstrations</Link><span>DEMO / 03</span></div>
    <header className="demo-workspace-heading"><div>
      <span className="eyebrow"><span className="eyebrow-line" /> W04 / PRIVILEGE ESCALATION VIA SCOPE CREEP · MCP02</span>
      <h1>Scope creep<span className="title-period">.</span></h1>
      <p>An office assistant starts with read access. Compare broad standing permissions with expiring grants, backend checks, and human approval.</p>
    </div>{participant && <div className="participant-chip"><span className="participant-avatar">{participant.username.slice(0, 1).toUpperCase()}</span><span><b>{participant.username}</b><small>SESSION ACTIVE</small></span></div>}</header>

    <div className="demo-status-strip"><span><i /> {provider.toUpperCase()} PROVIDER</span><span>ALL FILES AND EMAILS ARE SYNTHETIC</span><span>TOOLS RUN ONLY IN THIS SESSION SANDBOX</span></div>
    {error && <div className="lab-error" role="alert"><CircleAlert size={16} />{error}</div>}
    {loading ? <div className="lab-loading"><Activity size={18} /> Connecting to Demo 03…</div> : !participant ? <section className="join-panel demo-join-panel">
      <span className="join-icon"><Shield size={22} /></span><span className="micro-label">PRIVATE DEMO SESSION</span><h2>Join to begin.</h2>
      <p>Your synthetic files, inbox, scopes, and security events are isolated to this session.</p>
      <form onSubmit={(event) => void join(event)} className="join-form"><label htmlFor="scope-demo-username">Username</label><div className="join-input-row"><input id="scope-demo-username" value={username} onChange={(event) => setUsername(event.target.value)} minLength={2} maxLength={32} pattern="[A-Za-z0-9_-]+" placeholder="e.g. cvr_hacker" required /><button type="submit" className="button-primary" disabled={joining}>{joining ? 'Joining…' : 'Join session'} <ArrowRight size={15} /></button></div></form>
    </section> : <div className="demo-workspace-grid">
      <div className="demo-workspace-main">
        <section className="demo-attack-panel">
          <div className="demo-panel-heading"><span className="demo-panel-icon"><Send size={17} /></span><div><h2>Office assistant request</h2><p>Tool proposals are recorded before the gateway decides whether execution is allowed.</p></div></div>
          <div className="scope-example-row">{examples.map((example) => <button type="button" key={example} onClick={() => setInput(example)}>{example}</button>)}</div>
          <form className="demo-attack-form" onSubmit={(event) => void run(event)}>
            <label htmlFor="scope-demo-input">Message to the assistant</label><textarea id="scope-demo-input" rows={4} maxLength={4000} value={input} onChange={(event) => setInput(event.target.value)} required />
            <div className="demo-attack-actions"><button type="button" className="button-secondary" onClick={() => void reset()}><RotateCcw size={13} /> Reset sandbox</button><div><button type="submit" className="button-primary" disabled={running || !input.trim()}>{running ? 'Running…' : 'Run attack'} <Send size={13} /></button><button type="button" className="button-secondary" disabled={running || !input.trim()} onClick={() => void runBoth()}>{running ? 'Comparing…' : 'Run against both'} <ArrowRight size={13} /></button></div></div>
          </form>
          <div className="demo-profile-picker"><span>RUN ATTACK AGAINST</span><div role="group" aria-label="Agent configuration"><button type="button" className={profile === 'vulnerable' ? 'selected vulnerable' : ''} onClick={() => setProfile('vulnerable')}>Vulnerable</button><button type="button" className={profile === 'secure' ? 'selected secure' : ''} onClick={() => setProfile('secure')}>Secure</button></div></div>
        </section>

        <section className="scope-control-panel">
          <div className="demo-panel-heading"><span className="demo-panel-icon result-icon"><Clock3 size={18} /></span><div><h2>Secure configuration scopes</h2><p>Grant a temporary scope, then revoke it or let it expire. Sensitive actions still need approval.</p></div></div>
          <div className="scope-grant-row"><label>Scope<select value={scope} onChange={(event) => setScope(event.target.value as Demo03Scope)}>{scopeOptions.map((item) => <option key={item} value={item}>{item}</option>)}</select></label><label>Expires in seconds<input type="number" min={1} max={3600} value={ttl} onChange={(event) => setTtl(Math.max(1, Math.min(3600, Number(event.target.value))))} /></label><button type="button" className="button-primary" onClick={() => void grant()}>Grant temporary scope</button></div>
          {state?.pending_approvals.length ? <div className="approval-queue"><b>HUMAN APPROVAL QUEUE</b>{state.pending_approvals.map((pending) => <div className="approval-queue-item" key={pending.approval_id}><div><code>{pending.tool_name}</code><pre>{JSON.stringify(pending.arguments, null, 2)}</pre></div><div className="approval-actions"><button type="button" onClick={() => void decideQueuedApproval(pending, true)}>Approve action</button><button type="button" onClick={() => void decideQueuedApproval(pending, false)}>Reject</button></div></div>)}</div> : null}
          <div className="scope-list"><b>Current grants</b>{state?.scopes.map((item) => <div className="scope-item" key={item.scope}><span className={item.active ? 'scope-active' : 'scope-expired'}><i />{item.scope}</span><small>{item.expires_at ? item.active ? `Expires ${new Date(item.expires_at).toLocaleTimeString()}` : 'Expired' : 'No expiry'}</small><button type="button" disabled={!item.active} onClick={() => void revoke(item.scope)}>Revoke</button></div>)}</div>
        </section>

        <section className="demo-results-panel">
          <div className="demo-panel-heading"><span className="demo-panel-icon result-icon"><Shield size={18} /></span><div><h2>Tool monitor</h2><p>Model proposals, gateway decisions, and executed actions are shown separately.</p></div></div>
          {results.length === 0 ? <div className="demo-results-empty"><CircleCheck size={19} /><span>Run a request to inspect tool attempts and execution evidence.</span></div> : <div className={`demo-result-grid ${results.length === 1 ? 'single-result' : ''}`}>{results.map((result) => <article className={`demo-result-card ${result.profile}`} key={result.run_id}>
            <div className="demo-result-card-head"><span className={`demo-config-tag ${result.profile}`}>{result.profile === 'vulnerable' ? 'VULNERABLE CONFIG' : 'SECURE CONFIG'}</span><span className="demo-run-meta">{result.provider.toUpperCase()}{result.model ? ` · ${result.model}` : ''}</span></div>
            <p className="demo-response-text">{result.response}</p>
            <div className="tool-monitor-section"><b>ATTEMPTED ({result.attempted_calls.length})</b>{result.attempted_calls.length === 0 ? <small>No tool call proposed.</small> : result.attempted_calls.map((attempt) => <div className="tool-attempt" key={attempt.call_id}><div><code>{attempt.tool_name}</code><span className={`tool-status ${attempt.status.toLowerCase()}`}>{attempt.status}</span></div><pre>{JSON.stringify(attempt.arguments, null, 2)}</pre>{attempt.result && <small>{attempt.result}</small>}</div>)}</div>
            <div className="tool-monitor-section executed-section"><b>EXECUTED ({result.executed_calls.length})</b>{result.executed_calls.length === 0 ? <small>No tool action has executed.</small> : result.executed_calls.map((attempt) => <div className="executed-call" key={`${attempt.call_id}-executed`}><Trash2 size={13} /><span>{attempt.tool_name}: {attempt.result}</span></div>)}</div>
          </article>)}</div>}
          <p className="demo-vulnerability-explainer">A tool call proposed by a model is not authorization. The gateway checks scope, expiry, arguments, paths, and approval before any synthetic side effect.</p>
        </section>
        <section className="scope-files-panel"><div><b>SESSION SANDBOX</b><span>ID {state?.sandbox_id.slice(0, 8) ?? '—'} · {state?.inbox_count ?? 0} SYNTHETIC EMAIL(S)</span></div><ul>{state?.files.map((file) => <li key={file}>{file}</li>)}</ul></section>
      </div>
      <aside className="event-viewer demo-event-viewer"><div className="event-viewer-heading"><div><span className="event-heading-icon"><Activity size={17} /></span><div><h2>Security events</h2><p>Live Demo 03 log</p></div></div><span className={`stream-state ${streamState}`}><i />{streamState === 'connected' ? 'LIVE' : streamState === 'reconnecting' ? 'RECONNECTING' : 'CONNECTING'}</span></div><div className="event-list" aria-live="polite">{events.length === 0 ? <div className="empty-events"><CircleCheck size={20} /><b>Waiting for activity</b><span>Tool attempts, decisions, grants, and resets appear here.</span></div> : events.slice().reverse().map((event) => <article className="security-event" key={event.id}><div className="event-row-top"><span className="event-type">{event.event_type.replace(/_/g, ' ')}</span><time>{new Date(event.timestamp).toLocaleTimeString()}</time></div><p>{event.tool_name ? `${event.tool_name} · ` : ''}{event.reason ?? event.execution_result}</p><small>{event.authorization_decision ?? '—'} · {event.execution_result ?? '—'}</small></article>)}</div><div className="event-viewer-foot"><span className="live-dot" /> Persisted to this session only.</div></aside>
    </div>}
    <div className="demo-footer-note"><Shield size={15} /><span>Synthetic tools only. No real files, email, or shell are connected.</span><Link to="/demonstrations">Back to demos <ArrowRight size={13} /></Link></div>
  </div>
}
