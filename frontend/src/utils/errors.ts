import { ApiError } from '../services/api'

// Friendlier copy for error codes a patient is likely to meet. The backend message is
// already human-readable; these add guidance on what to do next.
const FRIENDLY: Record<string, string> = {
  SLOT_ALREADY_BOOKED: 'Someone else booked this time a moment ago. Please pick another available slot.',
  SLOT_UNAVAILABLE: 'This slot is no longer offered by the hospital. Please pick another time.',
  SLOT_IN_PAST: 'This slot has already started. Please pick a later time.',
  PATIENT_TIME_CONFLICT: 'You already have an appointment that overlaps this time.',
  CHECK_IN_NOT_TODAY: 'Check-in opens on the day of your appointment.',
  CHECK_IN_CLOSED: 'Online check-in for this appointment has closed. Please speak to the hospital desk.',
  NETWORK_ERROR: 'Cannot reach the server. Check your connection and try again.',
  TOKEN_EXPIRED: 'Your session has expired. Please sign in again.',
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return FRIENDLY[error.code] ?? error.message
  }
  if (error instanceof Error) return error.message
  return 'Something went wrong. Please try again.'
}

export function errorCode(error: unknown): string | null {
  return error instanceof ApiError ? error.code : null
}

/** Field-level messages from a 422 VALIDATION_ERROR response. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !Array.isArray(error.details)) return {}
  const out: Record<string, string> = {}
  for (const item of error.details as { field?: string; message?: string }[]) {
    if (item.field && item.message) out[item.field] = item.message.replace(/^Value error, /, '')
  }
  return out
}
