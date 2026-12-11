import { type FormEvent, useId } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { useAuth, useSession } from '@/lib/hooks'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const current = useSession()
  const auth = useAuth(mode)
  const navigate = useNavigate()
  const id = useId()

  if (current) return <Navigate to="/contracts" replace />

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>
    auth.mutate(data, { onSuccess: () => navigate('/contracts') })
  }

  const fields =
    mode === 'register'
      ? [
          { name: 'organization', label: 'Organization', type: 'text', autoComplete: 'organization' },
          { name: 'name', label: 'Your name', type: 'text', autoComplete: 'name' },
          { name: 'email', label: 'Work email', type: 'email', autoComplete: 'email' },
          { name: 'password', label: 'Password (10+ characters)', type: 'password', autoComplete: 'new-password', minLength: 10 },
        ]
      : [
          { name: 'email', label: 'Work email', type: 'email', autoComplete: 'email' },
          { name: 'password', label: 'Password', type: 'password', autoComplete: 'current-password' },
        ]

  return (
    <main className="grid min-h-dvh place-items-center px-5 py-12">
      <div className="w-full max-w-sm">
        <p className="font-serif text-2xl font-semibold">Clausewise</p>
        <p className="mt-2 text-ink-soft">Read every contract like your best lawyer would, in minutes.</p>
        <h1 className="mt-10 text-xl font-semibold">{mode === 'login' ? 'Sign in' : 'Create your workspace'}</h1>
        <form onSubmit={submit} className="mt-6 grid gap-4">
          {fields.map((field) => (
            <div key={field.name}>
              <label htmlFor={`${id}-${field.name}`} className="mb-1 block text-sm font-medium">
                {field.label}
              </label>
              <input
                id={`${id}-${field.name}`}
                required
                className="w-full rounded border border-rule bg-white px-3 py-2 focus:border-ink focus:outline-none"
                {...field}
              />
            </div>
          ))}
          {auth.error && (
            <p role="alert" className="text-sm text-high">
              {auth.error.message}
            </p>
          )}
          <button type="submit" disabled={auth.isPending} className="rounded bg-ink px-4 py-2.5 font-medium text-white disabled:opacity-60">
            {mode === 'login' ? 'Sign in' : 'Create workspace'}
          </button>
        </form>
        <p className="mt-6 text-sm text-ink-soft">
          {mode === 'login' ? (
            <>
              New here? <Link to="/register" className="text-ink underline underline-offset-4">Create a workspace</Link>
            </>
          ) : (
            <>
              Already have an account? <Link to="/login" className="text-ink underline underline-offset-4">Sign in</Link>
            </>
          )}
        </p>
      </div>
    </main>
  )
}
