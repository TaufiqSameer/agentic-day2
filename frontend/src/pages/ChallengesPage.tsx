import { useEffect, useState } from 'react'
import { ArrowRight, ArrowUpRight, CircleCheck, LockKeyhole, Swords, Trophy } from 'lucide-react'
import { Link } from 'react-router-dom'
import { challenges } from '../data/catalog'
import { getCurrentSession, type Participant } from '../services/agentService'
import { getChallengeBoard, type ChallengeBoard } from '../services/challengeService'

const activeChallengeIds = new Set(['01', '03'])

export function ChallengesPage() {
  const [participant, setParticipant] = useState<Participant | null>(null)
  const [board, setBoard] = useState<ChallengeBoard | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    void getCurrentSession()
      .then(async (current) => {
        if (!active) return
        setParticipant(current)
        if (current) {
          const currentBoard = await getChallengeBoard()
          if (active) setBoard(currentBoard)
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Could not load challenge progress.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  return (
    <div className="listing-page challenge-listing page-wrap">
      <div className="listing-hero">
        <div>
          <span className="eyebrow"><span className="eyebrow-line" /> PARTICIPANT-LED · 05 MISSIONS</span>
          <h1>Challenge arena<span className="title-period">.</span></h1>
          <p>Practice your security instincts against intentionally vulnerable AI agents. The first two missions are ready, with server-validated progress and per-user GDG flags.</p>
        </div>
        <div className="listing-hero-mark challenge-mark"><Swords size={39} strokeWidth={1.1} /><span>W08 / 02 ACTIVE</span></div>
      </div>

      {!participant ? (
        <div className="arena-callout"><span className="arena-lock"><LockKeyhole size={17} /></span><p><b>Join a participant session to save challenge progress.</b> Open Agent Lab to join, then return here; flags and scores are tied to your user.</p><Link to="/lab">Open Agent Lab <ArrowRight size={14} /></Link></div>
      ) : (
        <div className="arena-callout arena-score-callout"><span className="arena-lock"><Trophy size={17} /></span><p><b>{participant.username}</b> · {board?.completed_count ?? 0} challenges completed</p><span className="arena-total-score">{board?.total_points ?? 0} PTS</span></div>
      )}

      {error ? <div className="challenge-board-error">{error}</div> : null}
      <div className="listing-toolbar"><span><b>01—05</b> / CHALLENGE BOARD</span><span className="toolbar-status"><i className={loading ? 'amber-dot' : ''} /> {loading ? 'LOADING PROGRESS' : '02 MISSIONS ACTIVE'}</span></div>
      <div className="challenge-list">
        {challenges.map((challenge) => {
          const progress = board?.items.find((item) => item.id === challenge.id)
          const active = progress?.active ?? activeChallengeIds.has(challenge.id)
          const status = progress?.status ?? (active ? 'AVAILABLE' : 'LOCKED')
          const complete = status === 'COMPLETED'
          const label = challengeStatus(status)
          const to = `/challenges/${challenge.id}`
          return (
            <Link to={to} className={`challenge-row ${active ? 'challenge-row-active' : 'challenge-row-locked'}`} key={challenge.id}>
              <span className="challenge-id">{challenge.id}</span>
              <span className="challenge-main"><span className="challenge-title-line"><strong>{challenge.title}</strong><small className={active ? 'challenge-live-label' : ''}>{label}</small></span><span>{challenge.category}</span></span>
              <span className={`difficulty difficulty-${challenge.difficulty.toLowerCase()}`}><i />{challenge.difficulty}</span>
              <span className="challenge-points">{complete ? progress?.points_awarded : progress?.points_if_submitted ?? challenge.points}<small>PTS</small></span>
              <span className="challenge-lock">{active ? complete ? <CircleCheck size={16} /> : <ArrowRight size={15} /> : <LockKeyhole size={15} />}</span>
            </Link>
          )
        })}
      </div>
      <div className="listing-note"><span className="note-icon"><Swords size={17} /></span><p>Flags use the <b>GDG{'{…}'}</b> format. The backend checks challenge evidence, unlocks flags per user, and awards points once after valid submission. Hints reduce the score by 10% each.</p><Link to="/demonstrations">Explore demonstrations <ArrowRight size={15} /></Link></div>
      <div className="listing-bottom-link"><Link to="/resources">Want to prepare? <span>Browse resources <ArrowUpRight size={14} /></span></Link></div>
    </div>
  )
}

function challengeStatus(status: string): string {
  if (status === 'COMPLETED') return 'COMPLETED'
  if (status === 'FLAG_UNLOCKED') return 'FLAG UNLOCKED'
  if (status === 'IN_PROGRESS') return 'IN PROGRESS'
  if (status === 'AVAILABLE') return 'ACTIVE NOW'
  return 'COMING SOON'
}
