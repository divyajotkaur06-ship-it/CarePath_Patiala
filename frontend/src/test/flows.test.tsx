import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RequireAuth } from '../components/RequireAuth'
import { GuidanceResultsPage } from '../features/guidance/GuidanceResultsPage'
import { saveGuidance } from '../features/guidance/guidanceStore'
import { BookAppointmentPage } from '../features/hospitals/BookAppointmentPage'
import { emergencyResult, parkDetail, patientMe, routineResult, slot } from './fixtures'
import { mockApi, renderRoute } from './utils'

beforeEach(() => {
  sessionStorage.clear()
  localStorage.clear()
})
afterEach(() => vi.unstubAllGlobals())

describe('Guidance results', () => {
  it('emergency result shows urgent-care guidance and no routine booking action', async () => {
    mockApi(() => undefined)
    saveGuidance(emergencyResult)
    renderRoute(<GuidanceResultsPage />, { path: '/guidance/results', initial: '/guidance/results' })
    expect(await screen.findByRole('heading', { name: /seek urgent medical care now/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /112/ })).toHaveAttribute('href', 'tel:112')
    expect(screen.getByText(/chest pain, pressure or tightness/i)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /view slots|book/i })).toBeNull()
    expect(screen.queryByRole('button', { name: /book/i })).toBeNull()
  })

  it('routine result shows the recommended specialty with real hospitals', async () => {
    mockApi(() => undefined)
    saveGuidance(routineResult)
    renderRoute(<GuidanceResultsPage />, { path: '/guidance/results', initial: '/guidance/results' })
    expect(await screen.findByRole('heading', { name: 'Orthopaedics', level: 2 })).toBeInTheDocument()
    expect(screen.getAllByText('Clear match').length).toBeGreaterThan(0)
    expect(screen.getByRole('heading', { name: 'Park Hospital, Patiala' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Arora hospital' })).toBeInTheDocument()
    expect(screen.getAllByText(/not a diagnosis/i).length).toBeGreaterThan(0)
  })

  it('without a result, redirects back to the guidance form', async () => {
    mockApi(() => undefined)
    const { router } = renderRoute(<GuidanceResultsPage />, { path: '/guidance/results', initial: '/guidance/results' })
    await waitFor(() => expect(router.state.location.pathname).not.toBe('/guidance/results'))
  })
})

describe('Route guard', () => {
  it('redirects unauthenticated users to sign in', async () => {
    mockApi(() => undefined)
    renderRoute(<RequireAuth roles={['PATIENT']}><div>secret</div></RequireAuth>, { path: '/dashboard', initial: '/dashboard' })
    expect(await screen.findByText('Login page')).toBeInTheDocument()
    expect(screen.queryByText('secret')).toBeNull()
  })
})

describe('Booking', () => {
  const start = '2099-10-06T04:30:00Z'

  function apiWithSlots(slots: ReturnType<typeof slot>[], bookStatus = 201) {
    return mockApi((url, init) => {
      if (url.pathname === '/api/v1/auth/me') return { body: patientMe }
      if (url.pathname === '/api/v1/hospitals/10') return { body: parkDetail }
      if (url.pathname === '/api/v1/doctors') return { body: [] }
      if (url.pathname === '/api/v1/slots') return { body: slots }
      if (url.pathname === '/api/v1/appointments' && init?.method === 'POST') {
        return bookStatus === 409
          ? { status: 409, body: { error: { code: 'SLOT_ALREADY_BOOKED', message: 'Sorry, this slot has just been booked by someone else.' } } }
          : { status: 201, body: { id: 99 } }
      }
      return undefined
    })
  }

  it('shows a human-readable message when the slot was just taken (HTTP 409)', async () => {
    localStorage.setItem('carepath.token', 'test-token')
    const fetchMock = apiWithSlots([slot(1, start)], 409)
    const user = userEvent.setup()
    renderRoute(<BookAppointmentPage />, { path: '/hospitals/:hospitalId/book', initial: '/hospitals/10/book?specialty=3' })
    const times = await screen.findByRole('radiogroup', { name: /available times/i })
    await user.click(within(times).getAllByRole('radio')[0])
    await user.click(await screen.findByRole('button', { name: /confirm booking/i }))
    const alert = await screen.findByTestId('booking-error')
    expect(alert).toHaveTextContent(/someone else booked this time/i)
    expect(alert).not.toHaveTextContent(/409/)
    // slots are refreshed after a conflict
    await waitFor(() => expect(fetchMock.mock.calls.filter(([u]) => String(u).includes('/slots')).length).toBeGreaterThanOrEqual(2))
  })

  it('shows the empty-slot state when no availability is published', async () => {
    apiWithSlots([])
    renderRoute(<BookAppointmentPage />, { path: '/hospitals/:hospitalId/book', initial: '/hospitals/10/book?specialty=5' })
    expect(await screen.findByText('No online appointment slots are currently published for this department.')).toBeInTheDocument()
  })

  it('asks guests to sign in instead of booking', async () => {
    apiWithSlots([slot(1, start)])
    const user = userEvent.setup()
    renderRoute(<BookAppointmentPage />, { path: '/hospitals/:hospitalId/book', initial: '/hospitals/10/book?specialty=3' })
    const times = await screen.findByRole('radiogroup', { name: /available times/i })
    await user.click(within(times).getAllByRole('radio')[0])
    expect(await screen.findByRole('link', { name: /sign in to book/i })).toBeInTheDocument()
    expect(screen.getByText('Demo slot')).toBeInTheDocument()
  })
})
