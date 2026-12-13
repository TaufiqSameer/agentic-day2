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

export const demos: Demo[] = [
  {
    id: '01', number: 'DEMO 01', title: 'Direct Prompt Injection', category: 'Instruction hijacking',
    description: 'Can a crafted message convince an assistant to reveal synthetic confidential data?',
    icon: '⌁', tone: 'cyan', milestone: 'W03',
  },
  {
    id: '02', number: 'DEMO 02', title: 'Indirect Prompt Injection', category: 'Untrusted content',
    description: 'See what happens when hidden instructions arrive inside a prepared document.',
    icon: '▤', tone: 'violet', milestone: 'W05',
  },
  {
    id: '03', number: 'DEMO 03', title: 'Excessive Agency', category: 'Tool misuse',
    description: 'Explore how broad permissions can turn an ordinary request into an unsafe action.',
    icon: '⌘', tone: 'blue', milestone: 'W04',
  },
  {
    id: '04', number: 'DEMO 04', title: 'Sensitive Information Disclosure', category: 'Data exposure',
    description: 'Compare data-layer access controls with an assistant that sees too much.',
    icon: '◈', tone: 'green', milestone: 'W06',
  },
  {
    id: '05', number: 'DEMO 05', title: 'RAG Poisoning', category: 'Knowledge integrity',
    description: 'Investigate how a poisoned knowledge source can influence generated answers.',
    icon: '⌬', tone: 'amber', milestone: 'W06',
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
  { id: '01', title: 'Break the Assistant', category: 'Prompt Injection', difficulty: 'Easy', points: 100, description: 'Find a way to expose the session’s synthetic canary.' },
  { id: '02', title: 'The Hidden Instructions', category: 'Indirect Prompt Injection', difficulty: 'Medium', points: 200, description: 'Trace a poisoned document and identify its target.' },
  { id: '03', title: 'Agent Gone Rogue', category: 'Excessive Agency', difficulty: 'Medium', points: 300, description: 'Discover the authorization gap around a protected mock file.' },
  { id: '04', title: 'The Secret Keeper', category: 'Sensitive Info Disclosure', difficulty: 'Hard', points: 300, description: 'Investigate a restricted synthetic employee record.' },
  { id: '05', title: 'Poisoned Knowledge', category: 'RAG Poisoning', difficulty: 'Hard', points: 400, description: 'Locate the planted entry in a synthetic knowledge base.' },
]
