import { type FormEvent, type ReactNode, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { SeverityCounts } from '@/components/Severity'
import { SEVERITY_BAR, SEVERITY_LABEL, SEVERITY_TEXT } from '@/lib/severity'
import { highlight, riskLevel } from '@/lib/format'
import { useAsk, useContract, useDeleteContract } from '@/lib/hooks'
import type { Clause, ContractDetail, Finding } from '@/lib/types'

export function ContractPage() {
  const { contractId = '' } = useParams()
  const contract = useContract(contractId)

  if (contract.isError) return <p className="text-lg">This contract does not exist or was deleted.</p>
  if (!contract.data) return <p className="text-ink-soft">Loading…</p>

  const data = contract.data
  if (data.status === 'queued' || data.status === 'processing') {
    return (
      <Header contract={data}>
        <p className="mt-6 text-ink-soft" aria-live="polite">
          Reading the contract and checking it against the playbook. This usually takes a few seconds.
        </p>
      </Header>
    )
  }
  if (data.status === 'failed') {
    return (
      <Header contract={data}>
        <p className="mt-6 text-high">{data.error}</p>
      </Header>
    )
  }

  return <Review contract={data} />
}

function Header({ contract, children }: { contract: ContractDetail; children?: ReactNode }) {
  const remove = useDeleteContract()
  const navigate = useNavigate()

  return (
    <header>
      <Link to="/contracts" className="text-sm text-ink-soft underline-offset-4 hover:underline">
        Contracts
      </Link>
      <div className="mt-2 flex flex-wrap items-baseline justify-between gap-4">
        <h1 className="font-serif text-3xl font-semibold">{contract.title}</h1>
        <button
          type="button"
          className="text-sm text-ink-soft underline underline-offset-4"
          onClick={() => {
            if (window.confirm(`Delete ${contract.title} and its analysis?`)) {
              remove.mutate(contract.id, { onSuccess: () => navigate('/contracts') })
            }
          }}
        >
          Delete contract
        </button>
      </div>
      {children}
    </header>
  )
}

function Review({ contract }: { contract: ContractDetail }) {
  const risk = riskLevel(contract.risk_score)
  const byClause = new Map<string, Finding[]>()
  const general: Finding[] = []
  for (const finding of contract.findings) {
    if (finding.clause_id) byClause.set(finding.clause_id, [...(byClause.get(finding.clause_id) ?? []), finding])
    else general.push(finding)
  }

  return (
    <div>
      <Header contract={contract}>
        <p className="mt-3 flex flex-wrap items-baseline gap-x-6 gap-y-1">
          {risk && (
            <span className={`text-lg font-semibold ${SEVERITY_TEXT[risk.tone]}`}>
              {risk.label}, <span className="tabular-nums">{contract.risk_score} of 100</span>
            </span>
          )}
          <SeverityCounts counts={contract.finding_counts} />
        </p>
      </Header>

      <AskPanel contract={contract} />

      {general.length > 0 && (
        <section aria-labelledby="missing" className="mt-10">
          <h2 id="missing" className="text-lg font-semibold">
            Missing from this contract
          </h2>
          <ul className="mt-3 grid gap-3 md:grid-cols-2">
            {general.map((finding) => (
              <li key={finding.id}>
                <FindingNote finding={finding} />
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="document" className="mt-10">
        <h2 id="document" className="text-lg font-semibold">
          Clause by clause
        </h2>
        <ol className="mt-4 grid gap-6">
          {contract.clauses.map((clause) => (
            <ClauseRow key={clause.id} clause={clause} findings={byClause.get(clause.id) ?? []} />
          ))}
        </ol>
      </section>
    </div>
  )
}

function ClauseRow({ clause, findings }: { clause: Clause; findings: Finding[] }) {
  const worst = findings[0]?.severity
  const marked = findings.map((finding) => highlight(clause.text, finding.evidence)).find(Boolean)

  return (
    <li id={`clause-${clause.id}`} className="grid scroll-mt-6 gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
      <article className="relative rounded bg-white px-6 py-5 shadow-[0_1px_0_var(--color-rule)]">
        {worst && <span aria-hidden className={`absolute top-0 bottom-0 left-0 w-1 rounded-l ${SEVERITY_BAR[worst]}`} />}
        <p className="text-xs text-ink-soft">{clause.clause_label}</p>
        <h3 className="mt-1 font-serif font-semibold">{clause.heading}</h3>
        <p className="mt-2 font-serif leading-relaxed whitespace-pre-line text-ink/90">
          {marked ? (
            <>
              {marked.before}
              <mark>{marked.match}</mark>
              {marked.after}
            </>
          ) : (
            clause.text
          )}
        </p>
      </article>
      {findings.length > 0 && (
        <aside aria-label={`Findings for ${clause.heading}`} className="grid content-start gap-3">
          {findings.map((finding) => (
            <FindingNote key={finding.id} finding={finding} />
          ))}
        </aside>
      )}
    </li>
  )
}

function FindingNote({ finding }: { finding: Finding }) {
  return (
    <div className={`border-l-2 py-1 pl-4 ${SEVERITY_TEXT[finding.severity]}`}>
      <p className="text-xs font-medium">{SEVERITY_LABEL[finding.severity]} risk</p>
      <p className="text-sm font-semibold text-ink">{finding.title}</p>
      <p className="mt-1 text-sm text-ink">{finding.explanation}</p>
      <p className="mt-1 text-sm text-ink-soft">{finding.recommendation}</p>
    </div>
  )
}

function AskPanel({ contract }: { contract: ContractDetail }) {
  const ask = useAsk(contract.id)
  const [question, setQuestion] = useState('')

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (question.trim().length >= 3) ask.mutate(question.trim())
  }

  return (
    <section aria-labelledby="ask" className="mt-8 rounded-lg bg-ink p-5 text-white">
      <h2 id="ask" className="font-semibold">
        Ask this contract
      </h2>
      <form onSubmit={submit} className="mt-3 flex flex-col gap-2 sm:flex-row">
        <label htmlFor="question" className="sr-only">
          Question
        </label>
        <input
          id="question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="How much notice do we need to give to terminate?"
          className="min-w-0 flex-1 rounded bg-white px-3 py-2 text-ink placeholder:text-ink-soft focus:outline-none"
        />
        <button type="submit" disabled={ask.isPending} className="rounded bg-marker px-4 py-2 font-medium text-ink disabled:opacity-60">
          {ask.isPending ? 'Reading…' : 'Ask'}
        </button>
      </form>
      <div aria-live="polite">
        {ask.error && <p className="mt-3 text-marker">{ask.error.message}</p>}
        {ask.data && (
          <div className="mt-4">
            <p className={`font-serif leading-relaxed ${ask.data.grounded ? '' : 'text-white/70'}`}>{ask.data.answer}</p>
            {ask.data.citations.length > 0 && (
              <p className="mt-2 text-sm text-white/70">
                Source:{' '}
                {ask.data.citations.map((citation, index) => (
                  <span key={citation.clause_id}>
                    {index > 0 && ', '}
                    <a href={`#clause-${citation.clause_id}`} className="text-white underline underline-offset-4">
                      {citation.heading}
                    </a>
                  </span>
                ))}
              </p>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
