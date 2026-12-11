import { SEVERITY_LABEL, SEVERITY_TEXT } from '@/lib/severity'
import type { Severity } from '@/lib/types'

export function SeverityCounts({ counts }: { counts: Partial<Record<Severity, number>> }) {
  const order: Severity[] = ['high', 'medium', 'low']
  const present = order.filter((severity) => (counts[severity] ?? 0) > 0)
  if (present.length === 0) return <span className="text-ink-soft">No issues found</span>

  return (
    <span className="flex gap-3">
      {present.map((severity) => (
        <span key={severity} className={`font-medium tabular-nums ${SEVERITY_TEXT[severity]}`}>
          {counts[severity]} {SEVERITY_LABEL[severity].toLowerCase()}
        </span>
      ))}
    </span>
  )
}
