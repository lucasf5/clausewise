import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ContractDetail } from '@/lib/types'
import { ContractPage } from './ContractPage'

const contract: ContractDetail = {
  id: 'c1',
  title: 'Master services agreement',
  filename: 'msa.pdf',
  status: 'ready',
  risk_score: 35,
  language: 'en',
  error: null,
  created_at: '2026-12-01T10:00:00Z',
  analyzed_at: '2026-12-01T10:00:05Z',
  finding_counts: { high: 1, medium: 1 },
  clauses: [
    { id: 'k1', position: 0, heading: '3. Term and Renewal', text: 'It will automatically renew for one year.', clause_type: 'term', clause_label: 'Term and renewal' },
    { id: 'k2', position: 1, heading: '9. Governing Law', text: 'Laws of New York apply.', clause_type: 'governing_law', clause_label: 'Governing law' },
  ],
  findings: [
    { id: 'f1', clause_id: null, rule: 'missing_liability_cap', severity: 'high', title: 'No limitation of liability', explanation: 'No cap.', recommendation: 'Add a cap.', evidence: null },
    { id: 'f2', clause_id: 'k1', rule: 'auto_renewal', severity: 'medium', title: 'Renews automatically', explanation: 'Renews on its own.', recommendation: 'Track it.', evidence: 'automatically renew' },
  ],
}

function respond(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function renderPage() {
  const router = createMemoryRouter([{ path: '/contracts/:contractId', element: <ContractPage /> }], { initialEntries: ['/contracts/c1'] })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

describe('ContractPage', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows document-level gaps and annotates clauses with their findings', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(contract))
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Master services agreement' })).toBeInTheDocument()
    expect(screen.getByText('Needs review,', { exact: false })).toBeInTheDocument()

    const missing = screen.getByRole('region', { name: 'Missing from this contract' })
    expect(within(missing).getByText('No limitation of liability')).toBeInTheDocument()

    const notes = screen.getByRole('complementary', { name: 'Findings for 3. Term and Renewal' })
    expect(within(notes).getByText('Renews automatically')).toBeInTheDocument()
    expect(screen.getByText('automatically renew', { selector: 'mark' })).toBeInTheDocument()
    expect(screen.queryByRole('complementary', { name: 'Findings for 9. Governing Law' })).not.toBeInTheDocument()
  })

  it('answers questions and links to the cited clause', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) =>
      init?.method === 'POST'
        ? respond({ answer: 'It renews automatically for one year.', grounded: true, citations: [{ clause_id: 'k1', contract_id: 'c1', heading: '3. Term and Renewal' }] })
        : respond(contract),
    )
    renderPage()

    await userEvent.type(await screen.findByLabelText('Question'), 'Does it renew?')
    await userEvent.click(screen.getByRole('button', { name: 'Ask' }))

    expect(await screen.findByText('It renews automatically for one year.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '3. Term and Renewal' })).toHaveAttribute('href', '#clause-k1')
    const [, init] = fetchMock.mock.calls.find(([, options]) => options?.method === 'POST') ?? []
    expect(JSON.parse(String(init?.body))).toEqual({ question: 'Does it renew?' })
  })

  it('explains why a document could not be analyzed', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond({ ...contract, status: 'failed', error: 'Scanned PDFs need OCR before upload.' }))
    renderPage()

    expect(await screen.findByText('Scanned PDFs need OCR before upload.')).toBeInTheDocument()
  })
})
