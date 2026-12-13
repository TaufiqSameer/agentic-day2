import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return <div className="upcoming-page page-wrap"><div className="upcoming-card"><span className="eyebrow"><span className="eyebrow-line" /> ERROR / 404</span><h1>Route not found<span className="title-period">.</span></h1><p>This path is outside the AgentShield lab map.</p><Link className="back-link" to="/"><ArrowLeft size={14} /> Return home</Link></div></div>
}
