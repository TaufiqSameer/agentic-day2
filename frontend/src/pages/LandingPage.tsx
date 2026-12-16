import { motion, useReducedMotion } from 'framer-motion'
import { ArrowDown, ArrowRight, ArrowUpRight, BookOpen, Braces, Fingerprint, KeyRound, ScanEye, Shield, ShieldCheck, Swords, Terminal, Workflow, Zap } from 'lucide-react'
import { Link } from 'react-router-dom'
import { demos } from '../data/catalog'
import { SectionHeading } from '../components/SectionHeading'

const vulnerabilities = [
  { icon: Braces, title: 'LLM01 · Prompt Injection', text: 'Malicious instructions aimed directly at the model or embedded in prepared documents.' },
  { icon: Fingerprint, title: 'LLM02 · Sensitive Information Disclosure', text: 'Restricted data exposed through model context or outputs.' },
  { icon: ShieldCheck, title: 'ASI09 · Human-Agent Trust Exploitation', text: 'A human reviewer is misled by an agent summary or request.' },
  { icon: KeyRound, title: 'MCP01 · Token Mismanagement & Secret Exposure', text: 'Synthetic credentials appear in agent context, configuration, or logs.' },
  { icon: Workflow, title: 'MCP02 · Privilege Escalation via Scope Creep', text: 'Excessive or lasting permissions let an agent take unauthorized actions.' },
  { icon: Shield, title: 'MCP03 · Tool Poisoning', text: 'Malicious instructions are hidden in synthetic tool metadata or outputs.' },
]
const journey = [
  { n: '01', icon: BookOpen, title: 'Learn', text: 'Get clear on the threat and why it matters.' },
  { n: '02', icon: ScanEye, title: 'Observe', text: 'See the attack path and the evidence it leaves.' },
  { n: '03', icon: Swords, title: 'Experiment', text: 'Try attacks in a contained synthetic sandbox.' },
  { n: '04', icon: ShieldCheck, title: 'Secure', text: 'Apply controls that hold even when a model is manipulated.' },
]

function HeroShowcase() {
  return (
    <aside className="hero-showcase" aria-label="AgentShield preview and learning paths">
      <div className="hero-console">
        <div className="console-topbar">
          <span className="console-lights"><i /><i /><i /></span>
          <span className="console-title"><Terminal size={13} /> AGENTSHIELD / PREVIEW</span>
          <span className="console-static">STATIC</span>
        </div>
        <div className="console-code" aria-label="Static code illustration">
          <div><span className="code-line">01</span><code><b>const</b> agent = <em>buildAgent</em>();</code></div>
          <div><span className="code-line">02</span><code><b>await</b> agent.<em>inspect</em>(input);</code></div>
          <div><span className="code-line">03</span><code>policy.<em>authorize</em>(toolCall);</code></div>
          <div className="console-prompt"><span>➜</span> Security is engineered<span className="console-caret">_</span></div>
        </div>
        <span className="console-footnote">ILLUSTRATION ONLY · NO AGENT RUNNING</span>
      </div>
      <Link className="featured-scenario" to="/demonstrations/01">
        <span className="featured-badge"><Zap size={18} fill="currentColor" /></span>
        <span className="featured-label">WORKSPACES READY · W03 + W04</span>
        <h2>Direct Prompt<br />Injection</h2>
        <p>Try a direct prompt injection and compare the backend evidence for vulnerable and secure agents.</p>
        <span className="featured-arrow"><ArrowUpRight size={18} /></span>
        <span className="featured-watermark">01</span>
      </Link>
      <div className="hero-shortcuts">
        <Link to="/demonstrations" className="shortcut-tile shortcut-orange"><span>LEARN</span><b>Demonstrations</b><ArrowRight size={18} /></Link>
        <Link to="/challenges" className="shortcut-tile shortcut-green"><span>PRACTICE</span><b>Challenges</b><ArrowRight size={18} /></Link>
      </div>
    </aside>
  )
}

export function LandingPage() {
  const reduceMotion = useReducedMotion()
  const rise = reduceMotion ? {} : { initial: { opacity: 0, y: 18 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, amount: 0.15 }, transition: { duration: 0.55 } }

  return (
    <>
      <section className="hero-section page-wrap">
        <div className="hero-copy hero-panel">
          <motion.div className="hero-copy-inner" {...rise}>
            <div className="hero-kicker"><span className="live-dot" /> INTERACTIVE AI SECURITY PLAYGROUND</div>
            <h1>WHERE<br />AI MEETS<br /><span>SECURITY</span></h1>
            <p className="hero-tagline">Break the AI. Understand the threat. Secure the future.</p>
            <p className="hero-description">Explore the security vulnerabilities of LLMs and agentic AI. Experience real-world attack scenarios, understand how agents can be compromised, and learn how to defend them.</p>
            <div className="hero-actions">
              <Link to="/demonstrations" className="button-primary">Explore demonstrations <ArrowRight size={17} /></Link>
              <Link to="/challenges" className="button-secondary">Enter challenge arena <ArrowUpRight size={16} /></Link>
            </div>
            <div className="hero-footnote"><ShieldCheck size={15} /> Every exercise runs inside a synthetic sandbox.</div>
          </motion.div>
        </div>
        <Link className="hero-panel-arrow" to="/demonstrations" aria-label="Jump into demonstrations"><ArrowUpRight size={22} /></Link>
        <HeroShowcase />
        <a className="scroll-cue" href="#what-is-agentshield"><span>SCROLL TO EXPLORE</span><ArrowDown size={14} /></a>
        <div className="hero-index"><span>01</span><i /> FOUNDATIONS</div>
      </section>

      <section className="intro-section section-pad" id="what-is-agentshield">
        <div className="page-wrap intro-grid">
          <motion.div {...rise}><SectionHeading eyebrow="01 / THE PLAYGROUND" title="Understand the system. Then test its limits." /></motion.div>
          <motion.div className="intro-body" {...rise}>
            <p>AgentShield is a hands-on learning space for the risks that appear when language models can read information, use tools, and take action.</p>
            <p>Follow an attack from input to impact, then see how application-level controls can prevent unauthorized access and actions—even if the model follows malicious instructions.</p>
            <Link className="text-link" to="/resources">Explore the learning resources <ArrowRight size={15} /></Link>
          </motion.div>
        </div>
        <div className="page-wrap concept-grid">
          <article className="concept-card"><span className="concept-icon cyan"><Braces size={19} /></span><span className="micro-label">THE INPUT</span><h3>LLM security</h3><p>Understand how instructions, context, and model behavior shape an answer.</p></article>
          <article className="concept-card"><span className="concept-icon violet"><Workflow size={19} /></span><span className="micro-label">THE ACTION</span><h3>Agentic AI security</h3><p>Learn what changes when an assistant can call tools and affect a system.</p></article>
          <article className="concept-card"><span className="concept-icon green"><ShieldCheck size={19} /></span><span className="micro-label">THE CONTROL</span><h3>Engineered defenses</h3><p>Enforce authorization, validation, and data boundaries in application code.</p></article>
        </div>
      </section>

      <section className="modules-section section-pad">
        <div className="page-wrap">
          <div className="module-heading-row">
            <SectionHeading eyebrow="02 / CHOOSE YOUR PATH" title="Two ways to learn." description="Start with a guided walkthrough, or put your instincts to work in the arena." />
            <span className="module-counter"><span>01</span> / 02</span>
          </div>
          <div className="module-cards">
            <Link to="/demonstrations" className="module-card demo-module">
              <div className="module-card-top"><span className="module-icon"><ScanEye size={20} /></span><span className="module-index">TRACK 01 <ArrowUpRight size={14} /></span></div>
              <span className="micro-label">PRESENTER-LED · GUIDED</span>
              <h3>See how AI<br />vulnerabilities work.</h3>
              <p>Explore real attack scenarios side by side. Understand where the vulnerable system fails and how security controls change the outcome.</p>
              <span className="module-card-link">Explore demonstrations <ArrowRight size={15} /></span>
              <span className="module-watermark">01</span>
            </Link>
            <Link to="/challenges" className="module-card challenge-module">
              <div className="module-card-top"><span className="module-icon"><Swords size={20} /></span><span className="module-index">TRACK 02 <ArrowUpRight size={14} /></span></div>
              <span className="micro-label">PARTICIPANT-LED · HANDS-ON</span>
              <h3>Put your knowledge<br />to the test.</h3>
              <p>Attack intentionally vulnerable agents in isolated sandboxes, discover security weaknesses, and solve hands-on challenges.</p>
              <span className="module-card-link">Enter challenge arena <ArrowRight size={15} /></span>
              <span className="module-watermark">02</span>
            </Link>
          </div>
        </div>
      </section>

      <section className="vulnerability-section section-pad">
        <div className="page-wrap vulnerability-layout">
          <div className="vulnerability-intro">
            <SectionHeading eyebrow="03 / THE THREAT LANDSCAPE" title="Know what you’re up against." description="A closer look at common failure modes in language model applications and agentic systems." />
            <div className="vulnerability-note"><span className="note-icon"><Shield size={17} /></span><p>Models can be manipulated. Reliable security comes from controls around the model, enforced by the application.</p></div>
          </div>
          <div className="vulnerability-list">
            {vulnerabilities.map((item, index) => <article key={item.title} className="vulnerability-row"><span className="vuln-number">0{index + 1}</span><span className="vuln-icon"><item.icon size={19} /></span><div><h3>{item.title}</h3><p>{item.text}</p></div><ArrowUpRight className="vuln-arrow" size={16} /></article>)}
          </div>
        </div>
      </section>

      <section className="journey-section section-pad">
        <div className="page-wrap">
          <SectionHeading eyebrow="04 / YOUR LEARNING JOURNEY" title="From curiosity to capability." description="Build an instinct for secure AI systems, one step at a time." align="center" />
          <div className="journey-grid">
            {journey.map((step, index) => <article className="journey-step" key={step.n}>
              <div className="journey-top"><span>{step.n}</span><step.icon size={19} /><i className={index === journey.length - 1 ? 'last' : ''} /></div>
              <h3>{step.title}</h3><p>{step.text}</p>
            </article>)}
          </div>
        </div>
      </section>

      <section className="closing-section page-wrap">
        <div className="closing-panel">
          <div className="closing-decoration"><div /><div /><div /></div>
          <span className="eyebrow"><span className="eyebrow-line" /> START EXPLORING</span>
          <h2>Security starts with<br /><span>understanding.</span></h2>
          <p>Step inside the lab and see what happens when AI meets the real world.</p>
          <Link className="button-primary" to="/demonstrations">Enter AgentShield <ArrowRight size={16} /></Link>
          <span className="closing-index">AS / LAB</span>
        </div>
      </section>
      <div className="sr-only">Demonstrations planned: {demos.length}</div>
    </>
  )
}
