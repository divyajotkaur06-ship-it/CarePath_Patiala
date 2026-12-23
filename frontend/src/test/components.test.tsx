import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SourceLink } from '../components/common'
import { HospitalCard } from '../components/HospitalCard'
import { ApiError } from '../services/api'
import { errorMessage } from '../utils/errors'
import { dayKey, formatTime, istDateTimeToIso, isHttpUrl } from '../utils/format'
import { aroraSummary, parkSummary } from './fixtures'
import { renderRoute } from './utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('utils', () => {
  it('maps a 409 double-booking conflict to a human-readable message', () => {
    const msg = errorMessage(new ApiError(409, 'SLOT_ALREADY_BOOKED', 'raw backend message'))
    expect(msg).toMatch(/someone else booked this time/i)
    expect(msg).not.toMatch(/409|conflict|integrity/i)
  })

  it('falls back to the backend message for unknown codes', () => {
    expect(errorMessage(new ApiError(400, 'SOMETHING', 'Readable backend message.'))).toBe('Readable backend message.')
  })

  it('formats times in India Standard Time regardless of device timezone', () => {
    expect(formatTime('2026-10-05T04:30:00Z')).toMatch(/10:00/)
    expect(dayKey('2026-10-05T20:00:00Z')).toBe('2026-10-06') // 01:30 IST next day
    expect(istDateTimeToIso('2026-10-06', '09:30')).toBe('2026-10-06T09:30:00+05:30')
  })

  it('only treats http(s) values as URLs', () => {
    expect(isHttpUrl('https://gmcpatiala.edu.in/rajindra-hospital/')).toBe(true)
    expect(isHttpUrl('Arihant hospital')).toBe(false)
    expect(isHttpUrl('javascript:alert(1)')).toBe(false)
    expect(isHttpUrl(null)).toBe(false)
  })
})

describe('SourceLink', () => {
  it('renders a link only when a real source URL exists', () => {
    renderRoute(<SourceLink url="https://amarhospital.com/" />)
    expect(screen.getByRole('link', { name: /source web page/i })).toHaveAttribute('href', 'https://amarhospital.com/')
  })

  it('renders nothing for a non-URL source value and never claims verification', () => {
    const { container } = renderRoute(
      <div data-testid="wrap">
        <SourceLink url="Arihant hospital" />
        <SourceLink url={null} />
      </div>,
    )
    expect(container.querySelector('a')).toBeNull()
    expect(screen.queryByText(/verified/i)).toBeNull()
  })
})

describe('HospitalCard', () => {
  it('shows imported directory data and no fabricated fields', () => {
    renderRoute(<HospitalCard hospital={parkSummary} highlightSlug="cardiology" bookSpecialtyId={3} showTier />)
    expect(screen.getByRole('heading', { name: 'Park Hospital, Patiala' })).toBeInTheDocument()
    expect(screen.getByText(/Urban Estate/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /call park hospital/i })).toHaveAttribute('href', 'tel:07448000000')
    expect(screen.getByRole('link', { name: /source available/i })).toBeInTheDocument()
    expect(screen.getByText('2 online slots')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'View slots' })).toHaveAttribute('href', '/hospitals/10/book?specialty=3')
    const text = document.body.textContent ?? ''
    expect(text).not.toMatch(/rating|review|₹|fee|km away|distance|beds?\b|wait time/i)
  })

  it('shows a flagged directory number as text with a note, never as a call link', () => {
    const note = 'This number may be incomplete in the source directory (for example a missing leading 0).'
    renderRoute(<HospitalCard hospital={{ ...aroraSummary, name: 'CHC Model Town', telephone: '176522237', telephone_note: note }} />)
    expect(screen.getByText('176522237')).toBeInTheDocument()
    expect(screen.getByText(note)).toBeInTheDocument()
    expect(document.querySelector('a[href^="tel:"]')).toBeNull()
  })

  it('marks missing data honestly and hides booking when no slots exist', () => {
    renderRoute(<HospitalCard hospital={aroraSummary} />)
    expect(screen.getByText('Address not listed')).toBeInTheDocument()
    expect(screen.getByText('No online slots published')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'View slots' })).toBeNull()
    expect(screen.queryByText(/source available/i)).toBeNull()
  })
})
