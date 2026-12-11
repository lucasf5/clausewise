export type ContractStatus = 'queued' | 'processing' | 'ready' | 'failed'
export type Severity = 'high' | 'medium' | 'low'

export interface User {
  id: string
  name: string
  email: string
  organization: { id: string; name: string }
}

export interface Session {
  access_token: string
  user: User
}

export interface ContractSummary {
  id: string
  title: string
  filename: string
  status: ContractStatus
  risk_score: number | null
  language: string | null
  error: string | null
  created_at: string
  analyzed_at: string | null
  finding_counts: Partial<Record<Severity, number>>
}

export interface Clause {
  id: string
  position: number
  heading: string
  text: string
  clause_type: string
  clause_label: string
}

export interface Finding {
  id: string
  clause_id: string | null
  rule: string
  severity: Severity
  title: string
  explanation: string
  recommendation: string
  evidence: string | null
}

export interface ContractDetail extends ContractSummary {
  clauses: Clause[]
  findings: Finding[]
}

export interface Answer {
  answer: string
  grounded: boolean
  citations: { clause_id: string; contract_id: string; heading: string }[]
}

export interface SearchHit {
  clause_id: string
  contract_id: string
  contract_title: string
  heading: string
  clause_label: string
  snippet: string
  score: number
}
