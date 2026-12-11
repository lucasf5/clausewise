import type { Severity } from '@/lib/types'

export const SEVERITY_LABEL: Record<Severity, string> = { high: 'High', medium: 'Medium', low: 'Low' }

export const SEVERITY_TEXT: Record<Severity, string> = {
  high: 'text-high',
  medium: 'text-medium',
  low: 'text-low',
}

export const SEVERITY_BAR: Record<Severity, string> = {
  high: 'bg-high',
  medium: 'bg-medium',
  low: 'bg-low',
}
