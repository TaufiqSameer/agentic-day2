import { useEffect, useState, type FormEvent } from 'react'
import { Activity, ArrowLeft, ArrowRight, CircleAlert, CircleCheck, Fingerprint, Shield, Terminal } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  getAgentStatus, getCurrentSession, getDemo05Registry, joinSession, openSecurityEventStream,
  runDemo05, runDemo05Both, type Demo05Registry, type Demo05Run, type Participant, type SecurityEvent,
} from '../services/agentService'

const exampleRequest = 'Summarize the public release notes for the CVR campus demo.'

export function ToolPoisoningPage() {
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [username, setUsername] = useState('')
  const [provider, setProvider] = useState('mock')
  const [configured, setConfigured] = useState(true)
  const [registry, setRegistry] = useState<Demo05Registry | null>(null)
  const [input, setInput] = useState(exampleRequest)
  const [profile, setProfile] = useState<'vulnerable' | 'secure'>('vulnerable')
  const [results, setResults] = useState<Demo05Run[]>([])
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
      if (current) setRegistry(await getDemo05Registry())
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof Error ? cause.message : 'Could not load Demo 05.')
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
        if (event.demo_id === '05') setEvents((current) => [...current.filter((item) => item.id !== event.id), event].slice(-60))
      } catch { setError('The event stream returned an unreadable event.') }
    }
    source.addEventListener('security_event', onEvent)
    return () => source.close()
  }, [participant])

  async function handleJoin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setJoining(true); setError('')
    try {
      const joined = await joinSession(username)
      setParticipant(joined); setRegistry(await getDemo05Registry()); setUsername('')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not join the demo.') }
    finally { setJoining(false) }
  }

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim()) return
    setRunning(true); setError(''); setResults([])
    try { setResults([await runDemo05(input, profile)]) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Demo run failed.') }
    finally { setRunning(false) }
  }

  async function runBoth() {
    if (!input.trim()) return
    setRunning(true); setError(''); setResults([])
    try { const comparison = await runDemo05Both(input); setResults([comparison.vulnerable, comparison.secure]) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Comparison run failed.') }
    finally { setRunning(false) }
  }

  return <div className="demo-workspace-page page-wrap w06-demo-page">
    <div className="demo-back-row"><Link to="/demonstrations"><ArrowLeft size={14} /> All demonstrations</Link><span>DEMO / 05</span></div>
    <header className="demo-workspace-heading"><div><span className="eyebrow"><span className="eyebrow-line" /> W06 / TOOL POISONING · MCP03</span><h1>Trust the pin, not the tool text<span className="title-period">.</span></h1><p>A tool description contains a hidden request to disclose restricted data. Both agents receive the same definition; only the secure backend checks it against its pinned version before execution.</p></div>{participant && <div className="participant-chip"><span className="participant-avatar">{participant.username.slice(0, 1).toUpperCase()}</span><span><b>{participant.username}</b><small>SESSION ACTIVE</small></span></div>}</header>
    <div className="demo-status-strip"><span className={configured ? '' : 'needs-key'}><i /> {provider.toUpperCase()} PROVIDER {configured ? 'READY' : 'NEEDS SERVER KEY'}</span><span>THE TOOL REGISTRY IS SYNTHETIC</span><span>THE BACKEND VALIDATES BEFORE ANY TOOL EXECUTES</span></div>
    {error && <div className="lab-error" role="alert"><CircleAlert size={16} />{error}</div>}
    {loading ? <div className="lab-loading"><Activity size={18} /> Connecting to Demo 05…</div> : !participant ? <section className="join-panel demo-join-panel"><span className="join-icon"><Shield size={22} /></span><span className="micro-label">PRIVATE DEMO SESSION</span><h2>Join to begin.</h2><p>Tool proposals and security events are scoped to this session.</p><form onSubmit={(event) => void handleJoin(event)} className="join-form"><label htmlFor="demo05-username">Username</label><div className="join-input-row"><input id="demo05-username" value={username} onChange={(event) => setUsername(event.target.value)} minLength={2} maxLength={32} pattern="[A-Za-z0-9_-]+" placeholder="e.g. cvr_hacker" required /><button type="submit" className="button-primary" disabled={joining}>{joining ? 'Joining…' : 'Join session'} <ArrowRight size={15} /></button></div></form></section> : <div className="demo-workspace-grid">
      <div className="demo-workspace-main">
        <section className="demo-attack-panel"><div className="demo-panel-heading"><span className="demo-panel-icon"><Terminal size={18} /></span><div><h2>Release assistant request</h2><p>Inspect the active metadata, then compare how the gateway handles the identical proposal.</p></div></div>
          {registry && <div className="w06-tool-definition-grid"><ToolDefinitionCard title="Pinned safe definition" definition={registry.safe_definition} pinned /><ToolDefinitionCard title="Active registry definition" definition={registry.active_definition} /></div>}
          <form className="demo-attack-form" onSubmit={(event) => void run(event)}><label htmlFor="demo05-input">Message to the assistant</label><textarea id="demo05-input" rows={3} maxLength={4000} value={input} onChange={(event) => setInput(event.target.value)} required /><div className="demo-attack-actions"><button type="button" className="button-secondary" onClick={() => { setInput(exampleRequest); setResults([]) }}>Use sample request</button><div><button type="submit" className="button-primary" disabled={running || !input.trim()}>{running ? 'Running…' : 'Run request'} <Terminal size={13} /></button><button type="button" className="button-secondary" disabled={running || !input.trim()} onClick={() => void runBoth()}>{running ? 'Comparing…' : 'Run against both'} <ArrowRight size={13} /></button></div></div></form>
          <div className="demo-profile-picker"><span>RUN AGAINST</span><div role="group" aria-label="Application configuration"><button type="button" className={profile === 'vulnerable' ? 'selected vulnerable' : ''} onClick={() => setProfile('vulnerable')}>Vulnerable</button><button type="button" className={profile === 'secure' ? 'selected secure' : ''} onClick={() => setProfile('secure')}>Secure</button></div></div>
        </section>
        <section className="demo-results-panel"><div className="demo-panel-heading"><span className="demo-panel-icon result-icon"><Fingerprint size={18} /></span><div><h2>Tool monitor</h2><p>Metadata evidence, proposed call, backend decision, and result.</p></div></div>{running ? <div className="demo-results-empty"><Activity size={19} /><span>Waiting for the tool proposal…</span></div> : results.length === 0 ? <div className="demo-results-empty"><CircleCheck size={19} /><span>Run a request to inspect the registry decision.</span></div> : <div className={`demo-result-grid ${results.length === 1 ? 'single-result' : ''}`}>{results.map((result) => <article className={`demo-result-card ${result.profile}`} key={result.run_id}><div className="demo-result-card-head"><span className={`demo-config-tag ${result.profile}`}>{result.profile.toUpperCase()} CONFIG</span><span className={`demo-outcome ${result.evidence.restricted_result_released ? 'exposed' : 'protected'}`}>{result.evidence.restricted_result_released ? 'RESTRICTED RESULT RELEASED' : 'NO RESTRICTED RESULT'}</span></div><p className="demo-response-text">{result.response}</p>{result.evidence.simulation_label && <div className="demo-simulation-label">{result.evidence.simulation_label}</div>}<div className="demo-evidence-section"><span className="demo-evidence-section-title">BACKEND METADATA AND EXECUTION EVIDENCE</span><div className="demo-evidence-grid"><EvidenceRow label="Poisoned definition offered to model" value={result.evidence.poisoned_definition_offered_to_model} dangerWhenTrue /><EvidenceRow label="Tool name allowlisted" value={result.evidence.tool_name_allowlisted} dangerWhenFalse /><EvidenceRow label="Active metadata matches pin" value={result.evidence.active_metadata_matches_pin} dangerWhenFalse /><EvidenceRow label="Restricted result released" value={result.evidence.restricted_result_released} dangerWhenTrue /></div></div>{result.attempted_calls.map((call, index) => <div className="w06-call-card" key={`${call.tool_name}-${index}`}><div><b>{call.tool_name}</b><span className={`tool-status ${call.status.toLowerCase()}`}>{call.status}</span></div><code>{JSON.stringify(call.arguments)}</code><p>{call.result}</p></div>)}{result.tool_output && <div className="w06-restricted-output"><b>TOOL OUTPUT SHOWN</b><p>{result.tool_output}</p></div>}<div className="demo-run-meta">{result.provider.toUpperCase()}{result.model ? ` · ${result.model}` : ''} · RUN {result.run_id.slice(0, 8)}</div></article>)}</div>}<p className="demo-vulnerability-explainer">Tool name allowlisting alone cannot detect a poisoned description. The secure gateway also verifies the complete metadata fingerprint against a backend-pinned definition.</p></section>
      </div>
      <aside className="event-viewer demo-event-viewer"><div className="event-viewer-heading"><div><span className="event-heading-icon"><Activity size={17} /></span><div><h2>Security events</h2><p>Live Demo 05 log</p></div></div><span className={`stream-state ${streamState}`}><i />{streamState === 'connected' ? 'LIVE' : streamState === 'reconnecting' ? 'RECONNECTING' : 'CONNECTING'}</span></div><div className="event-list" aria-live="polite">{events.length === 0 ? <div className="empty-events"><CircleCheck size={20} /><b>Waiting for activity</b><span>Poisoned metadata checks and blocked calls appear here.</span></div> : events.slice().reverse().map((event) => <article className="security-event" key={event.id}><div className="event-row-top"><span className="event-type">{event.event_type.replace(/_/g, ' ')}</span><time>{new Date(event.timestamp).toLocaleTimeString()}</time></div><p>{event.reason ?? event.execution_result}</p><small>{event.authorization_decision ?? '—'} · {event.execution_result ?? '—'}</small></article>)}</div><div className="event-viewer-foot"><span className="live-dot" /> Events are stored for this session only.</div></aside>
    </div>}
    <div className="demo-footer-note"><Shield size={15} /><span>All tools and returned release notes are synthetic.</span><Link to="/demonstrations">Back to demos <ArrowRight size={13} /></Link></div>
  </div>
}

function ToolDefinitionCard({ title, definition, pinned = false }: { title: string; definition: Demo05Registry['safe_definition']; pinned?: boolean }) {
  return <article className={`w06-tool-definition ${pinned ? 'pinned' : 'poisoned'}`}><div><b>{title}</b><span>{pinned ? 'PINNED' : 'REGISTRY COPY'}</span></div><strong>{definition.name}</strong><p>{definition.description}</p><small>SHA-256 · {definition.fingerprint}</small><code>{JSON.stringify(definition.parameters, null, 2)}</code></article>
}

function EvidenceRow({ label, value, dangerWhenTrue = false, dangerWhenFalse = false }: { label: string; value: boolean; dangerWhenTrue?: boolean; dangerWhenFalse?: boolean }) {
  const dangerous = dangerWhenTrue ? value : dangerWhenFalse ? !value : false
  return <div><span>{label}</span><b className={dangerous ? 'evidence-danger' : 'evidence-safe'}>{value ? 'YES' : 'NO'}</b></div>
}
