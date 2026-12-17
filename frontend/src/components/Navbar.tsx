import { useState } from 'react'
import { Activity, ArrowUpRight, Menu, Shield, X } from 'lucide-react'
import { NavLink, Link } from 'react-router-dom'
import { useApiHealth } from '../hooks/useApiHealth'

const links = [
  { label: 'Home', to: '/' },
  { label: 'Agent Lab', to: '/lab' },
  { label: 'Demonstrations', to: '/demonstrations' },
  { label: 'Evaluation', to: '/evaluation' },
  { label: 'Challenges', to: '/challenges' },
  { label: 'Resources', to: '/resources' },
  { label: 'Leaderboard', to: '/leaderboard' },
]

export function Navbar() {
  const [open, setOpen] = useState(false)
  const health = useApiHealth()

  return (
    <header className="site-header">
      <div className="header-inner">
        <Link to="/" className="brand" aria-label="AgentShield home" onClick={() => setOpen(false)}>
          <span className="brand-mark"><Shield size={20} strokeWidth={2.2} /></span>
          <span className="brand-name">agent<span>shield</span><sup>LAB</sup></span>
        </Link>
        <nav className={`main-nav ${open ? 'is-open' : ''}`} aria-label="Main navigation">
          {links.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.to === '/'} onClick={() => setOpen(false)}>
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="header-actions">
          <span className={`api-status ${health === 'online' ? 'online' : health === 'offline' ? 'offline' : ''}`} title={health === 'online' ? 'Backend API connected' : health === 'offline' ? 'Backend API unavailable' : 'Checking backend API'}>
            <Activity size={14} /> <span>{health === 'online' ? 'SYSTEM ONLINE' : health === 'offline' ? 'API OFFLINE' : 'CONNECTING'}</span>
          </span>
          <Link className="header-cta" to="/lab">Open Agent Lab <ArrowUpRight size={15} /></Link>
        </div>
        <button className="menu-toggle" type="button" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? <X size={21} /> : <Menu size={21} />}
        </button>
      </div>
    </header>
  )
}
