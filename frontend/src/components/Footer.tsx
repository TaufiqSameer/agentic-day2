import { ArrowUpRight, Shield } from 'lucide-react'
import { Link } from 'react-router-dom'

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-main page-wrap">
        <div className="footer-brand-block">
          <Link to="/" className="brand">
            <span className="brand-mark"><Shield size={19} /></span>
            <span className="brand-name">agent<span>shield</span><sup>LAB</sup></span>
          </Link>
          <p>AI can be manipulated.<br />Security must be engineered.</p>
        </div>
        <div className="footer-links">
          <div><span className="footer-label">EXPLORE</span><Link to="/demonstrations">Demonstrations</Link><Link to="/challenges">Challenges</Link></div>
          <div><span className="footer-label">LEARN</span><a href="/#what-is-agentshield">About</a><Link to="/resources">Resources</Link><a href="https://genai.owasp.org/llm-top-10/" target="_blank" rel="noreferrer">OWASP LLM Top 10 <ArrowUpRight size={12} /></a></div>
          <div><span className="footer-label">PROJECT</span><Link to="/leaderboard">Leaderboard</Link><span className="footer-muted">GitHub link coming soon</span></div>
        </div>
      </div>
      <div className="footer-bottom page-wrap">
        <span>© {new Date().getFullYear()} AgentShield Lab</span>
        <span className="footer-note"><span className="live-dot" /> Synthetic sandbox · No real systems are accessed</span>
      </div>
    </footer>
  )
}
