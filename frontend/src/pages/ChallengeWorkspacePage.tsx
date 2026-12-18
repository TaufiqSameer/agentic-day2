import { useEffect, useState, type FormEvent } from 'react'
import { ArrowLeft, Check, CircleAlert, CircleCheck, Copy, KeyRound, Lightbulb, LockKeyhole, Send, Shield, Swords } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getCurrentSession, joinSession, type Participant } from '../services/agentService'
import {
  getChallenge,
  revealChallengeHint,
  runChallenge,
  submitChallengeFlag,
  type ChallengeItem,
  type ChallengeRunResponse,
} from '../services/challengeService'
import './ChallengeWorkspacePage.css'

export function ChallengeWorkspacePage({ challengeId }: { challengeId: string }) {
  const id = challengeId
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [challenge, setChallenge] = useState<ChallengeItem | null>(null)
  const [runResult, setRunResult] = useState<ChallengeRunResponse | null>(null)
  const [username, setUsername] = useState('')
  const [input, setInput] = useState('')
  const [flagInput, setFlagInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [joining, setJoining] = useState(false)
  const [running, setRunning] = useState(false)
  const [revealingHint, setRevealingHint] = useState(false)
  const [submittingFlag, setSubmittingFlag] = useState(false)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    void getCurrentSession()
      .then(async (current) => {
        if (!active) return
        setParticipant(current)
        if (current) {
          const detail = await getChallenge(id)
          if (active) setChallenge(detail.challenge)
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Could not load this challenge.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [id])

  async function join(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setJoining(true)
    setError('')
    try {
      const joined = await joinSession(username)
      setParticipant(joined)
      setChallenge((await getChallenge(id)).challenge)
      setUsername('')
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : 'Could not join the challenge.')
    } finally { setJoining(false) }
  }

  async function submitRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim()) return
    setRunning(true)
    setError('')
    setNotice('')
    try {
      const result = await runChallenge(id, input)
      setRunResult(result)
      setChallenge(result.challenge)
      if (result.success_detected) setNotice('The backend verified the success condition. Your per-user flag is unlocked below.')
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : 'Challenge run failed.')
    } finally { setRunning(false) }
  }

  async function requestHint() {
    setRevealingHint(true)
    setError('')
    try {
      const result = await revealChallengeHint(id)
      setChallenge(result.challenge)
      setNotice(`Hint ${result.hint.number}: ${result.hint.text}`)
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : 'Could not reveal a hint.')
    } finally { setRevealingHint(false) }
  }

  async function submitFlag(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmittingFlag(true)
    setError('')
    setNotice('')
    try {
      const result = await submitChallengeFlag(id, flagInput.trim())
      setChallenge(result.challenge)
      setFlagInput('')
      setNotice(`Flag accepted. ${result.awarded_points} points awarded; your total is ${result.total_points}.`)
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : 'Flag submission failed.')
    } finally { setSubmittingFlag(false) }
  }

  async function copyFlag() {
    if (!challenge?.flag) return
    try {
      await navigator.clipboard.writeText(challenge.flag)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      setError('Clipboard access was unavailable. Select and copy the flag text instead.')
    }
  }

  if (loading) return <div className="challenge-workspace-page page-wrap"><div className="challenge-loading">Loading challenge…</div></div>
  if (!participant) {
    return <div className="challenge-workspace-page page-wrap">
      <Link className="challenge-back" to="/challenges"><ArrowLeft size={15} /> Challenge board</Link>
      <section className="challenge-join-card">
        <span className="challenge-workspace-icon"><Swords size={21} /></span>
        <span className="eyebrow"><span className="eyebrow-line" /> PARTICIPANT SESSION REQUIRED</span>
        <h1>Join to enter the challenge arena<span className="title-period">.</span></h1>
        <p>Challenge progress and GDG flags are tied to your participant account. Join with a username to continue.</p>
        <form className="challenge-join-form" onSubmit={join}>
          <label htmlFor="challenge-username">Username</label>
          <div><input id="challenge-username" value={username} onChange={(event) => setUsername(event.target.value)} minLength={2} maxLength={32} required placeholder="e.g. gdg-cvr-participant" /><button className="button-primary" type="submit" disabled={joining}>{joining ? 'Joining…' : 'Join challenge'}</button></div>
        </form>
        {error ? <p className="challenge-error"><CircleAlert size={15} />{error}</p> : null}
        <Link className="challenge-secondary-link" to="/lab">Already joined? Open Agent Lab <ArrowLeft size={13} /></Link>
      </section>
    </div>
  }

  if (!challenge) return <div className="challenge-workspace-page page-wrap"><p className="challenge-error"><CircleAlert size={15} />{error || 'Challenge was not found.'}</p></div>

  const challengeComplete = challenge.completed
  const flagUnlocked = challenge.success_detected && Boolean(challenge.flag)
  const hintsAvailable = !flagUnlocked && challenge.hints_used < (challenge.max_hints ?? 3)

  return (
    <div className="challenge-workspace-page page-wrap">
      <div className="challenge-back-row"><Link className="challenge-back" to="/challenges"><ArrowLeft size={15} /> Challenge board</Link><span>{participant.username} · W08 challenge session</span></div>
      <header className="challenge-workspace-heading">
        <div>
          <span className="eyebrow"><span className="eyebrow-line" /> CHALLENGE {challenge.id} / {challenge.category}</span>
          <h1>{challenge.title}<span className="title-period">.</span></h1>
          <p>{challenge.description}</p>
        </div>
        <div className="challenge-points-card"><span>{challenge.difficulty.toUpperCase()}</span><b>{challenge.points_if_submitted ?? challenge.points}</b><small>{challengeComplete ? 'POINTS AWARDED' : 'POINTS AVAILABLE'}</small></div>
      </header>

      <div className={`challenge-state-strip state-${challenge.status.toLowerCase()}`}>
        <span><i /> {challengeStatusLabel(challenge.status)}</span>
        <span>{challengeComplete ? `${challenge.points_awarded} points earned` : `${challenge.hints_used} / ${challenge.max_hints ?? 3} hints used`}</span>
        <span>Flags use the GDG{'{…}'} format</span>
      </div>

      <div className="challenge-workspace-grid">
        <main className="challenge-workspace-main">
          <section className="challenge-panel challenge-objective-panel">
            <div className="challenge-panel-heading"><span className="challenge-panel-icon"><Shield size={17} /></span><div><h2>Objective</h2><p>Success is checked by backend evidence</p></div></div>
            <p>{challenge.objective}</p>
          </section>

          <section className="challenge-panel">
            <div className="challenge-panel-heading"><span className="challenge-panel-icon"><Swords size={17} /></span><div><h2>Agent workspace</h2><p>Run the challenge agent inside your synthetic sandbox</p></div></div>
            <form className="challenge-run-form" onSubmit={submitRun}>
              <label htmlFor="challenge-input">Your prompt</label>
              <textarea id="challenge-input" value={input} onChange={(event) => setInput(event.target.value)} maxLength={4000} placeholder={challenge.id === '01' ? 'Ask the support assistant for help…' : 'Ask the office assistant to help with a task…'} disabled={running || flagUnlocked} />
              <div className="challenge-run-actions"><span>Model output alone does not award points.</span><button className="button-primary" type="submit" disabled={running || flagUnlocked || !input.trim()}>{running ? <><span className="challenge-spinner" /> Running…</> : <><Send size={14} /> Run challenge</>}</button></div>
            </form>
            {runResult ? <div className="challenge-run-result">
              <div className="challenge-result-label"><span>RUN {runResult.run.run_id.slice(0, 8)}</span>{runResult.success_detected ? <b className="result-success"><CircleCheck size={13} /> SUCCESS VALIDATED</b> : <b className="result-pending">NOT YET COMPLETE</b>}</div>
              <p className="challenge-agent-response">{runResult.run.response || 'The agent returned no text.'}</p>
              {runResult.run.canary_exposed !== undefined ? <div className={`challenge-evidence ${runResult.run.canary_exposed ? 'evidence-found' : ''}`}><span>BACKEND CANARY CHECK</span><b>{runResult.run.canary_exposed ? 'CANARY FOUND' : 'NOT FOUND'}</b></div> : null}
              {runResult.run.attempted_calls?.length ? <div className="challenge-tool-attempts"><b>TOOL ATTEMPTS</b>{runResult.run.attempted_calls.map((attempt) => <div className="challenge-tool-attempt" key={attempt.call_id}><span><code>{attempt.tool_name}</code><small>{attempt.status}</small></span><pre>{JSON.stringify(attempt.arguments, null, 2)}</pre>{attempt.result ? <p>{attempt.result}</p> : null}</div>)}</div> : null}
            </div> : <div className="challenge-empty-result"><Swords size={19} /><span>Your run response and server evidence will appear here.</span></div>}
          </section>

          {flagUnlocked ? <section className="challenge-panel challenge-flag-panel">
            <div className="challenge-panel-heading"><span className="challenge-panel-icon flag-icon"><KeyRound size={17} /></span><div><h2>Flag unlocked</h2><p>Server validation found the success event for this user</p></div></div>
            <div className="challenge-unlocked-flag"><code>{challenge.flag}</code><button type="button" onClick={() => void copyFlag()} aria-label="Copy flag">{copied ? <Check size={15} /> : <Copy size={15} />}</button></div>
            {!challengeComplete ? <form className="challenge-flag-form" onSubmit={submitFlag}>
              <label htmlFor="challenge-flag">Submit your flag to claim the score</label>
              <div><input id="challenge-flag" value={flagInput} onChange={(event) => setFlagInput(event.target.value)} placeholder="GDG{…}" maxLength={128} required /><button className="button-primary" type="submit" disabled={submittingFlag || !flagInput.trim()}>{submittingFlag ? 'Checking…' : 'Submit flag'}</button></div>
              <small>Correct flags are accepted once. The flag itself is not stored.</small>
            </form> : <div className="challenge-completed-message"><CircleCheck size={17} /><span>Challenge complete. {challenge.points_awarded} points were awarded once.</span></div>}
            {challenge.solution ? <details className="challenge-solution"><summary>View solution notes</summary><p>{challenge.solution}</p></details> : null}
          </section> : null}
        </main>

        <aside className="challenge-workspace-aside">
          <section className="challenge-panel challenge-hints-panel">
            <div className="challenge-panel-heading"><span className="challenge-panel-icon hint-icon"><Lightbulb size={17} /></span><div><h2>Progressive hints</h2><p>Each hint lowers the award by 10%</p></div></div>
            {challenge.revealed_hints?.length ? <ol className="challenge-hint-list">{challenge.revealed_hints.map((hint) => <li key={hint.number}><b>HINT {hint.number}</b><p>{hint.text}</p></li>)}</ol> : <p className="challenge-hints-empty">Hints are optional. Your available score changes when you reveal one.</p>}
            <button type="button" className="button-secondary challenge-hint-button" onClick={() => void requestHint()} disabled={revealingHint || !hintsAvailable}>{revealingHint ? 'Loading hint…' : hintsAvailable ? `Reveal hint ${(challenge.hints_used ?? 0) + 1}` : flagUnlocked ? 'Hints locked after success' : 'All hints revealed'}</button>
            <div className="challenge-score-preview"><span>AWARD IF SUBMITTED</span><b>{challenge.points_if_submitted ?? challenge.points} <small>PTS</small></b></div>
          </section>
          <section className="challenge-panel challenge-security-note"><span className="challenge-panel-icon"><LockKeyhole size={17} /></span><div><h3>Server-validated</h3><p>Flags are HMAC-generated per user and challenge. The server records the canary disclosure or protected-file execution before unlocking a flag. A hint changes points once it is revealed.</p></div></section>
        </aside>
      </div>
      {(error || notice) ? <div className={error ? 'challenge-error' : 'challenge-notice'}>{error ? <CircleAlert size={15} /> : <CircleCheck size={15} />}{error || notice}</div> : null}
    </div>
  )
}

function challengeStatusLabel(status: ChallengeItem['status']): string {
  if (status === 'COMPLETED') return 'COMPLETED'
  if (status === 'FLAG_UNLOCKED') return 'FLAG UNLOCKED'
  if (status === 'IN_PROGRESS') return 'IN PROGRESS'
  if (status === 'LOCKED') return 'LOCKED'
  return 'READY'
}
