import { NavLink, Navigate, Outlet } from 'react-router'
import { session } from '@/lib/session'
import { useSession } from '@/lib/hooks'

export function Shell() {
  const current = useSession()
  if (!current) return <Navigate to="/login" replace />

  return (
    <div className="min-h-dvh">
      <header className="border-b border-rule bg-white">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-5 py-3">
          <span className="font-serif text-lg font-semibold">Clausewise</span>
          <nav aria-label="Main" className="flex gap-1 text-sm">
            {[
              { to: '/contracts', label: 'Contracts' },
              { to: '/search', label: 'Search' },
            ].map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => `rounded px-3 py-1.5 ${isActive ? 'bg-ink text-white' : 'hover:bg-slate-paper'}`}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-4 text-sm">
            <span className="hidden text-ink-soft sm:inline">{current.user.organization.name}</span>
            <button type="button" className="underline underline-offset-4" onClick={() => session.set(null)}>
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-8">
        <Outlet />
      </main>
    </div>
  )
}
