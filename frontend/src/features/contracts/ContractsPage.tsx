import { type DragEvent, useRef, useState } from 'react'
import { Link } from 'react-router'
import { SeverityCounts } from '@/components/Severity'
import { SEVERITY_TEXT } from '@/lib/severity'
import { formatDate, riskLevel } from '@/lib/format'
import { useContracts, useUpload } from '@/lib/hooks'
import type { ContractSummary } from '@/lib/types'

const ACCEPT = '.pdf,.docx,.txt,.md'

export function ContractsPage() {
  const contracts = useContracts()
  const upload = useUpload()
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const send = (files: FileList | null) => {
    const file = files?.[0]
    if (file) upload.mutate(file)
  }

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setDragging(false)
    send(event.dataTransfer.files)
  }

  return (
    <div>
      <h1 className="font-serif text-3xl font-semibold">Contracts</h1>

      <div
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`mt-6 flex flex-col items-start gap-3 rounded-lg border-2 border-dashed px-6 py-6 sm:flex-row sm:items-center sm:justify-between ${
          dragging ? 'border-ink bg-white' : 'border-rule'
        }`}
      >
        <div>
          <p className="font-medium">Drop a contract to review it</p>
          <p className="text-sm text-ink-soft">PDF, DOCX or text, up to 10 MB, in English or Portuguese. Originals are deleted after analysis.</p>
        </div>
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={upload.isPending}
          className="shrink-0 rounded bg-ink px-4 py-2 font-medium text-white disabled:opacity-60"
        >
          {upload.isPending ? 'Uploading…' : 'Choose file'}
        </button>
        <input ref={input} type="file" accept={ACCEPT} className="sr-only" aria-label="Contract file" onChange={(event) => send(event.target.files)} />
      </div>
      {upload.error && (
        <p role="alert" className="mt-3 text-high">
          {upload.error.message}
        </p>
      )}

      {contracts.data?.length === 0 && (
        <p className="mt-10 text-ink-soft">No contracts yet. Upload one above, or try the samples in the repository&apos;s samples folder.</p>
      )}

      {contracts.data && contracts.data.length > 0 && (
        <table className="mt-8 w-full text-left">
          <thead className="border-b border-rule text-sm text-ink-soft">
            <tr>
              <th className="py-2 pr-4 font-normal">Contract</th>
              <th className="hidden py-2 pr-4 font-normal sm:table-cell">Uploaded</th>
              <th className="py-2 pr-4 font-normal">Risk</th>
              <th className="hidden py-2 font-normal md:table-cell">Findings</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {contracts.data.map((contract) => (
              <ContractRow key={contract.id} contract={contract} />
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

function ContractRow({ contract }: { contract: ContractSummary }) {
  const risk = riskLevel(contract.risk_score)

  return (
    <tr>
      <td className="py-3 pr-4">
        <Link to={`/contracts/${contract.id}`} className="font-medium underline-offset-4 hover:underline">
          {contract.title}
        </Link>
        <span className="block text-sm text-ink-soft">{contract.filename}</span>
      </td>
      <td className="hidden py-3 pr-4 text-sm text-ink-soft sm:table-cell">{formatDate(contract.created_at)}</td>
      <td className="py-3 pr-4 text-sm">
        {contract.status === 'ready' && risk ? (
          <span className={`font-medium ${SEVERITY_TEXT[risk.tone]}`}>
            {risk.label} <span className="tabular-nums">({contract.risk_score})</span>
          </span>
        ) : contract.status === 'failed' ? (
          <span className="text-high">Could not read</span>
        ) : (
          <span className="text-ink-soft">Analyzing…</span>
        )}
      </td>
      <td className="hidden py-3 text-sm md:table-cell">
        {contract.status === 'ready' ? <SeverityCounts counts={contract.finding_counts} /> : null}
      </td>
    </tr>
  )
}
