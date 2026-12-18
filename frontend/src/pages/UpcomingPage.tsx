import type { ReactNode } from 'react'
import { ArrowLeft, ArrowUpRight, BookOpen, Trophy } from 'lucide-react'
import { Link } from 'react-router-dom'

export function LeaderboardPage() {
  return <UpcomingPage title="Leaderboard" eyebrow="COMMUNITY / SCORES" icon={<Trophy size={31} />} description="Community rankings are planned for the next challenge milestone. Your Challenge 01 and 03 scores are already tracked on your challenge board." />
}

export function UpcomingPage({ title, eyebrow, icon, description }: { title: string; eyebrow: string; icon: ReactNode; description: string }) {
  return <div className="upcoming-page page-wrap">
    <div className="upcoming-card">
      <span className="upcoming-icon">{icon}</span>
      <span className="eyebrow"><span className="eyebrow-line" /> {eyebrow}</span>
      <h1>{title}<span className="title-period">.</span></h1>
      <p>{description}</p>
      <span className="upcoming-status"><span className="live-dot" /> UPCOMING MILESTONE</span>
      <div className="upcoming-links"><Link className="button-primary" to="/demonstrations">Explore demonstrations <ArrowUpRight size={15} /></Link><Link className="back-link" to="/"><ArrowLeft size={14} /> Back to home</Link></div>
    </div>
  </div>
}

export function ResourcesPage() {
  return <UpcomingPage title="Resources" eyebrow="LEARNING / LIBRARY" icon={<BookOpen size={31} />} description="A curated learning library is on the roadmap. For now, start with the OWASP Top 10 for LLM Applications." />
}
