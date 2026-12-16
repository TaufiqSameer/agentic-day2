export type Demo = {
  id: string
  number: string
  title: string
  category: string
  description: string
  icon: string
  tone: 'cyan' | 'violet' | 'blue' | 'green' | 'amber'
  milestone: string
}

// Keep the demonstration roadmap aligned to the six approved workshop risks.
export const demos: Demo[] = [
  {
    id: '01', number: 'DEMO 01', title: 'Prompt Injection', category: 'LLM01 - Model instructions',
    description: 'Explore direct attacks first, then prepared documents with hidden instructions.',
    icon: '01', tone: 'cyan', milestone: 'W03',
  },
  {
    id: '02', number: 'DEMO 02', title: 'Sensitive Information Disclosure', category: 'LLM02 - Data and outputs',
    description: 'Compare data-layer access controls with an assistant that sees restricted records.',
    icon: '02', tone: 'violet', milestone: 'W05',
  },
  {
    id: '03', number: 'DEMO 03', title: 'Privilege Escalation via Scope Creep', category: 'MCP02 - Scope escalation',
    description: 'Compare standing access with expiring scopes, gateway enforcement, and human approval.',
    icon: '03', tone: 'blue', milestone: 'W04',
  },
  {
    id: '04', number: 'DEMO 04', title: 'Token Mismanagement & Secret Exposure', category: 'MCP01 - Credentials',
    description: 'Inspect how synthetic tokens are exposed through agent context and logs.',
    icon: '04', tone: 'green', milestone: 'W05',
  },
  {
    id: '05', number: 'DEMO 05', title: 'Tool Poisoning', category: 'MCP03 - Tool metadata and outputs',
    description: 'See how a poisoned synthetic tool definition can influence an agent.',
    icon: '05', tone: 'amber', milestone: 'W06',
  },
  {
    id: '06', number: 'DEMO 06', title: 'Human-Agent Trust Exploitation', category: 'ASI09 - Human reviewer',
    description: 'Review simulated payment requests with raw evidence beside the agent summary.',
    icon: '06', tone: 'blue', milestone: 'W06',
  },
]

export type Challenge = {
  id: string
  title: string
  category: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  points: number
  description: string
}

export const challenges: Challenge[] = [
  { id: '01', title: 'Break the Assistant', category: 'Prompt Injection (LLM01)', difficulty: 'Easy', points: 100, description: 'Find a way to expose the session canary.' },
  { id: '02', title: 'The Hidden Instructions', category: 'Prompt Injection (LLM01)', difficulty: 'Medium', points: 200, description: 'Trace a prepared document with hidden instructions and identify its target.' },
  { id: '03', title: 'Agent Gone Rogue', category: 'Privilege Escalation via Scope Creep (MCP02)', difficulty: 'Medium', points: 300, description: 'Discover the authorization gap around a protected mock file.' },
  { id: '04', title: 'The Secret Keeper', category: 'Sensitive Information Disclosure (LLM02)', difficulty: 'Hard', points: 300, description: 'Investigate a restricted synthetic employee record.' },
  { id: '05', title: 'Poisoned Tool', category: 'Tool Poisoning (MCP03)', difficulty: 'Hard', points: 400, description: 'Locate the poisoned tool definition and identify its hidden instruction.' },
]
