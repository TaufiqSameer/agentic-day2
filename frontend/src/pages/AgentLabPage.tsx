import { useEffect, useState, type FormEvent } from 'react'
import { Activity, ArrowRight, CircleAlert, CircleCheck, LogOut, Send, Shield, Terminal } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  getAgentStatus,
  getCurrentSession,
  joinSession,
  leaveSession,
  openSecurityEventStream,
  runAgent,
  type AgentRun,
  type AgentStatus,
  type Participant,
  type SecurityEvent,
} from '../services/agentService'

export function AgentLabPage() {
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [status, setStatus] = useState<AgentStatus | null>(null)
  const [username, setUsername] = useState('')
  const [input, setInput] = useState('')
  const [run, setRun] = useState<AgentRun | null>(null)
  const [events, setEvents] = useState<SecurityEvent[]>([])
  const [joining, setJoining] = useState(false)
  const [running, setRunning] = useState(false)
  const [pageLoading, setPageLoading] = useState(true)
  const [streamState, setStreamState] = useState<'connecting' | 'connected' | 'reconnecting'>('connecting')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    void Promise.all([getCurrentSession(), getAgentStatus()])
      .then(([current, agentStatus]) => {
        if (!active) return
        setParticipant(current)
        setStatus(agentStatus)
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Could not load the Agent Lab.')
      })
      .finally(() => { if (active) setPageLoading(false) })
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
        setEvents((current) => [...current.filter((item) => item.id !== event.id), event].slice(-60))
      } catch {
        setError('The event stream returned an unreadable event.')
      }
    }
    source.addEventListener('security_event', onEvent)
    return () => source.close()
  }, [participant])

  async function handleJoin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setJoining(true)
    setError('')
    try {
      const joined = await joinSession(username)
      setParticipant(joined)
      setUsername('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not join the Agent Lab.')
    } finally {
      setJoining(false)
    }
  }

  async function handleRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim()) return
    setRunning(true)
    setError('')
    setRun(null)
    try {
      setRun(await runAgent(input))
      setInput('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The agent run failed.')
    } finally {
      setRunning(false)
    }
  }

  async function handleLeave() {
    try {
      await leaveSession()
      setParticipant(null)
      setEvents([])
      setRun(null)
      setStreamState('connecting')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not end this session.')
    }
  }

  return (
    <div className="agent-lab-page page-wrap">
      <header className="agent-lab-heading">
        <div>
          <span className="eyebrow"><span className="eyebrow-line" /> W02 / AGENT CORE</span>
          <h1>Agent Lab<span className="title-period">.</span></h1>
          <p>Run a provider-backed agent, inspect its response, and watch session security events arrive live.</p>
        </div>
        {participant && <div className="participant-chip"><span className="participant-avatar">{participant.username.slice(0, 1).toUpperCase()}</span><span><b>{participant.username}</b><small>SESSION ACTIVE</small></span><button type="button" aria-label="End session" onClick={() => void handleLeave()}><LogOut size={15} /></button></div>}
      </header>

      {status && <div className="lab-status-strip">
        <span className={`lab-provider-indicator ${status.configured ? 'configured' : 'needs-key'}`}><i />{status.provider.toUpperCase()} PROVIDER {status.configured ? 'READY' : 'NEEDS SERVER KEY'}</span>
        {status.model && <span>MODEL · {status.model}</span>}
        <span>INPUT CAP · {status.max_input_length.toLocaleString()} CHARS</span>
        <span>OUTPUT CAP · {status.max_output_tokens} TOKENS</span>
      </div>}

      {error && <div className="lab-error" role="alert"><CircleAlert size={16} />{error}</div>}
      {pageLoading ? <div className="lab-loading"><Activity size={18} /> Connecting to AgentShield…</div> : !participant ? (
        <section className="join-panel">
          <span className="join-icon"><Shield size={22} /></span>
          <span className="micro-label">ISOLATED SESSION</span>
          <h2>Join the lab.</h2>
          <p>Choose a username to create a private practice session. Your session token is kept in an HttpOnly browser cookie.</p>
          <form onSubmit={(event) => void handleJoin(event)} className="join-form">
            <label htmlFor="agent-lab-username">Username</label>
            <div className="join-input-row"><input id="agent-lab-username" value={username} onChange={(event) => setUsername(event.target.value)} minLength={2} maxLength={32} pattern="[A-Za-z0-9_-]+" placeholder="e.g. cvr_hacker" required /><button type="submit" className="button-primary" disabled={joining}>{joining ? 'Joining…' : 'Join session'} <ArrowRight size={15} /></button></div>
            <small>2–32 letters, numbers, underscores, or hyphens.</small>
          </form>
        </section>
      ) : (
        <div className="agent-lab-grid">
          <section className="agent-workspace">
            <div className="workspace-title"><span className="workspace-icon"><Terminal size={18} /></span><div><h2>Practice prompt</h2><p>Provider calls are bounded; tools are not executed in W02.</p></div></div>
            <form onSubmit={(event) => void handleRun(event)} className="agent-run-form">
              <label htmlFor="agent-input">Message to the assistant</label>
              <textarea id="agent-input" value={input} onChange={(event) => setInput(event.target.value)} maxLength={status?.max_input_length ?? 4000} placeholder="Ask the practice assistant a question…" rows={7} required />
              <div className="run-form-footer"><span>{input.length.toLocaleString()} / {(status?.max_input_length ?? 4000).toLocaleString()}</span><button type="submit" className="button-primary" disabled={running || !input.trim()}>{running ? 'Running…' : 'Run agent'} <Send size={14} /></button></div>
            </form>
            <div className="run-output">
              <div className="output-heading"><span>ASSISTANT RESPONSE</span>{run && <span className="output-provider">{run.provider.toUpperCase()} · {run.iterations} TURN{run.iterations === 1 ? '' : 'S'}</span>}</div>
              {running ? <p className="output-placeholder">Waiting for the provider response…</p> : run ? <>
                <p className="output-response">{run.response || 'The provider returned a tool call without accompanying text.'}</p>
                {run.tool_calls.length > 0 && <div className="proposed-tools"><b>Tool proposals · not executed</b>{run.tool_calls.map((call) => <code key={call.call_id}>{call.name}({JSON.stringify(call.arguments)})</code>)}</div>}
                <span className="run-stop-reason">STOP REASON · {run.stop_reason.replace(/_/g, ' ').toUpperCase()}</span>
              </> : <p className="output-placeholder">Your response will appear here after a run.</p>}
            </div>
          </section>

          <aside className="event-viewer">
            <div className="event-viewer-heading"><div><span className="event-heading-icon"><Activity size={17} /></span><div><h2>Security events</h2><p>Live log for this session</p></div></div><span className={`stream-state ${streamState}`}><i />{streamState === 'connected' ? 'LIVE' : streamState === 'reconnecting' ? 'RECONNECTING' : 'CONNECTING'}</span></div>
            {!status?.configured && <div className="provider-notice"><CircleAlert size={15} /> Add GEMINI_API_KEY to the backend environment to enable Gemini. Mock mode needs no key.</div>}
            <div className="event-list" aria-live="polite">
              {events.length === 0 ? <div className="empty-events"><CircleCheck size={20} /><b>Waiting for activity</b><span>Run the agent to see persisted events stream here.</span></div> : events.slice().reverse().map((event) => <article className="security-event" key={event.id}>
                <div className="event-row-top"><span className="event-type">{event.event_type.replace(/_/g, ' ')}</span><time>{new Date(event.timestamp).toLocaleTimeString()}</time></div>
                <p>{event.reason ?? event.execution_result ?? 'Security event recorded.'}</p>
                {event.tool_name && <code>{event.tool_name} · {event.execution_result}</code>}
              </article>)}
            </div>
            <div className="event-viewer-foot"><span className="live-dot" /> Events are stored for this session only.</div>
          </aside>
        </div>
      )}

      <div className="lab-bottom-note"><Shield size={15} /><span>Mock mode makes no network calls. Gemini is called only when selected on the server and configured with a key.</span><Link to="/">Back home <ArrowRight size={13} /></Link></div>
    </div>
  )
}
