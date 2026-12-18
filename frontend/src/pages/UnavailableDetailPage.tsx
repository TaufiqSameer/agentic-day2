import { ArrowLeft, LockKeyhole } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

export function UnavailableDetailPage({ kind }: { kind: 'demonstration' | 'challenge' }) {
  const { id } = useParams()
  const isDemo = kind === 'demonstration'
  return <div className="upcoming-page page-wrap">
    <div className="upcoming-card detail-card">
      <span className="upcoming-icon"><LockKeyhole size={29} /></span>
      <span className="eyebrow"><span className="eyebrow-line" /> {isDemo ? 'DEMONSTRATION' : 'CHALLENGE'} / {id?.padStart(2, '0')}</span>
      <h1>{isDemo ? 'Workspace in progress' : 'Mission locked'}<span className="title-period">.</span></h1>
      <p>{isDemo ? 'This scenario is on the roadmap. Its interactive workspace will be added in a later milestone.' : 'This challenge is not active yet. Challenges 01 and 03 are available in the arena; more missions will arrive in a later milestone.'}</p>
      <span className="upcoming-status"><span className="live-dot" /> NOT YET AVAILABLE</span>
      <div className="upcoming-links"><Link className="back-link" to={isDemo ? '/demonstrations' : '/challenges'}><ArrowLeft size={14} /> Back to {isDemo ? 'demonstrations' : 'challenges'}</Link></div>
    </div>
  </div>
}
