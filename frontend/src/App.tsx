import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'
import { Shell } from '@/components/Shell'
import { AuthPage } from '@/features/auth/AuthPage'
import { ContractPage } from '@/features/contracts/ContractPage'
import { ContractsPage } from '@/features/contracts/ContractsPage'
import { SearchPage } from '@/features/search/SearchPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
})

const router = createBrowserRouter([
  { path: '/login', element: <AuthPage mode="login" /> },
  { path: '/register', element: <AuthPage mode="register" /> },
  {
    element: <Shell />,
    children: [
      { path: '/', element: <Navigate to="/contracts" replace /> },
      { path: '/contracts', element: <ContractsPage /> },
      { path: '/contracts/:contractId', element: <ContractPage /> },
      { path: '/search', element: <SearchPage /> },
    ],
  },
  { path: '*', element: <p className="p-10 text-lg">Page not found.</p> },
])

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
