import type { Session } from './types'

const KEY = 'clausewise.session'
const listeners = new Set<() => void>()

function read(): Session | null {
  try {
    const raw = window.sessionStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as Session) : null
  } catch {
    return null
  }
}

let current = read()

export const session = {
  get: (): Session | null => current,
  set(next: Session | null) {
    current = next
    try {
      if (next) window.sessionStorage.setItem(KEY, JSON.stringify(next))
      else window.sessionStorage.removeItem(KEY)
    } catch {
      return
    } finally {
      listeners.forEach((listener) => listener())
    }
  },
  subscribe(listener: () => void) {
    listeners.add(listener)
    return () => listeners.delete(listener)
  },
}
