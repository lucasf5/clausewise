import { useState } from 'react'
import { Link } from 'react-router'
import { useSearch } from '@/lib/hooks'

export function SearchPage() {
  const [draft, setDraft] = useState('')
  const [query, setQuery] = useState('')
  const results = useSearch(query)

  return (
    <div className="max-w-3xl">
      <h1 className="font-serif text-3xl font-semibold">Search all contracts</h1>
      <p className="mt-2 text-ink-soft">Finds clauses by meaning and by exact words, across every contract in your workspace.</p>
      <form
        className="mt-6 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          setQuery(draft)
        }}
      >
        <label htmlFor="search" className="sr-only">
          Search clauses
        </label>
        <input
          id="search"
          type="search"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="auto renewal notice period"
          className="min-w-0 flex-1 rounded border border-rule bg-white px-3 py-2 focus:border-ink focus:outline-none"
        />
        <button type="submit" className="rounded bg-ink px-4 py-2 font-medium text-white">
          Search
        </button>
      </form>

      <div aria-live="polite" className="mt-8">
        {results.isFetching && <p className="text-ink-soft">Searching…</p>}
        {results.data?.length === 0 && <p className="text-ink-soft">No clause matches “{query}”. Try other words or a shorter phrase.</p>}
        <ol className="grid gap-4">
          {results.data?.map((hit) => (
            <li key={hit.clause_id} className="rounded bg-white px-5 py-4">
              <p className="text-sm text-ink-soft">
                {hit.contract_title}, {hit.clause_label}
              </p>
              <Link to={`/contracts/${hit.contract_id}#clause-${hit.clause_id}`} className="mt-1 block font-serif font-semibold underline-offset-4 hover:underline">
                {hit.heading}
              </Link>
              <p className="mt-1 font-serif text-ink/80">{hit.snippet}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}
