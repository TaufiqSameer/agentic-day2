import { ArrowRight, ArrowUpRight, ScanEye } from 'lucide-react'
import { Link } from 'react-router-dom'
import { demos } from '../data/catalog'

const availableDemos = new Set(['01', '02', '03', '04', '05', '06'])

export function DemonstrationsPage() {
  return (
    <div className="listing-page page-wrap">
      <div className="listing-hero">
        <div>
          <span className="eyebrow"><span className="eyebrow-line" /> GUIDED LEARNING · 06 IN-SCOPE RISKS</span>
          <h1>Demonstrations<span className="title-period">.</span></h1>
          <p>See the same attack against vulnerable and secure configurations. Follow the evidence, understand what happened, and learn where defenses apply.</p>
        </div>
          <div className="listing-hero-mark"><ScanEye size={39} strokeWidth={1.1} /><span>W06 / DEMO 06</span></div>
      </div>
      <div className="listing-toolbar"><span><b>01—06</b> / IN-SCOPE RISKS</span><span className="toolbar-status"><i /> 06 WORKSPACES AVAILABLE</span></div>
      <div className="demo-grid">
        {demos.map((demo) => <article key={demo.id} className={`demo-card tone-${demo.tone} ${availableDemos.has(demo.id) ? 'demo-card-available' : ''}`}>
          <div className="demo-card-header"><span className="demo-glyph">{demo.icon}</span><span className="demo-number">{demo.number}</span></div>
          <span className="micro-label">{demo.category}</span>
          <h2>{demo.title}</h2><p>{demo.description}</p>
          <div className="demo-card-footer"><span className="status-pill"><i />{availableDemos.has(demo.id) ? ' WORKSPACE READY' : ' COMING LATER'}</span><span className="milestone-tag">{demo.milestone}</span></div>
          <Link className="card-hit-area" to={`/demonstrations/${demo.id}`} aria-label={availableDemos.has(demo.id) ? `Open ${demo.title} workspace` : `View ${demo.title} availability details`}><span className="sr-only">{availableDemos.has(demo.id) ? 'Open workspace' : 'Details'}</span></Link>
        </article>)}
      </div>
      <div className="listing-note"><span className="note-icon"><ScanEye size={17} /></span><p>All six in-scope risk demonstrations are ready to run. Choose a workspace to compare its vulnerable and secure configurations.</p><Link to="/resources">Read about the learning path <ArrowRight size={15} /></Link></div>
      <div className="listing-bottom-link"><Link to="/challenges">Looking for hands-on challenges? <span>Visit the arena <ArrowUpRight size={14} /></span></Link></div>
    </div>
  )
}
