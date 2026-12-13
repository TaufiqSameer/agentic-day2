import { ArrowRight, ArrowUpRight, LockKeyhole, Swords } from 'lucide-react'
import { Link } from 'react-router-dom'
import { challenges } from '../data/catalog'

export function ChallengesPage() {
  return (
    <div className="listing-page challenge-listing page-wrap">
      <div className="listing-hero">
        <div>
          <span className="eyebrow"><span className="eyebrow-line" /> PARTICIPANT-LED · 05 MISSIONS</span>
          <h1>Challenge arena<span className="title-period">.</span></h1>
          <p>Practice your security instincts against intentionally vulnerable AI agents. Each mission will run in an isolated synthetic environment.</p>
        </div>
        <div className="listing-hero-mark challenge-mark"><Swords size={39} strokeWidth={1.1} /><span>ARENA / 02</span></div>
      </div>
      <div className="arena-callout"><span className="arena-lock"><LockKeyhole size={17} /></span><p><b>Training ground in preparation.</b> Challenges are coming soon. No flags, scores, or challenge sessions are active yet.</p><span className="coming-soon-label">COMING SOON</span></div>
      <div className="listing-toolbar"><span><b>01—05</b> / CHALLENGE BOARD</span><span className="toolbar-status"><i className="amber-dot" /> MISSIONS IN DEVELOPMENT</span></div>
      <div className="challenge-list">
        {challenges.map((challenge) => <Link to={`/challenges/${challenge.id}`} className="challenge-row" key={challenge.id}>
          <span className="challenge-id">{challenge.id}</span>
          <span className="challenge-main"><span className="challenge-title-line"><strong>{challenge.title}</strong><small>COMING SOON</small></span><span>{challenge.category}</span></span>
          <span className={`difficulty difficulty-${challenge.difficulty.toLowerCase()}`}><i />{challenge.difficulty}</span>
          <span className="challenge-points">{challenge.points}<small>PTS</small></span>
          <span className="challenge-lock"><LockKeyhole size={15} /></span>
        </Link>)}
      </div>
      <div className="listing-note"><span className="note-icon"><Swords size={17} /></span><p>Point values and objectives are part of the planned challenge design. Completion tracking and scoring will arrive in later milestones.</p><Link to="/demonstrations">Explore demonstrations <ArrowRight size={15} /></Link></div>
      <div className="listing-bottom-link"><Link to="/resources">Want to prepare? <span>Browse resources <ArrowUpRight size={14} /></span></Link></div>
    </div>
  )
}
