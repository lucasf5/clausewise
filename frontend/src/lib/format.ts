export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(iso))
}

export function riskLevel(score: number | null): { label: string; tone: 'high' | 'medium' | 'low' } | null {
  if (score === null) return null
  if (score >= 50) return { label: 'High risk', tone: 'high' }
  if (score >= 20) return { label: 'Needs review', tone: 'medium' }
  return { label: 'Low risk', tone: 'low' }
}

export function highlight(text: string, evidence: string | null): { before: string; match: string; after: string } | null {
  if (!evidence) return null
  const core = evidence.replace(/^…|…$/g, '').trim()
  const index = text.replace(/\s+/g, ' ').indexOf(core)
  if (index < 0) return null
  const flat = text.replace(/\s+/g, ' ')
  return { before: flat.slice(0, index), match: core, after: flat.slice(index + core.length) }
}
