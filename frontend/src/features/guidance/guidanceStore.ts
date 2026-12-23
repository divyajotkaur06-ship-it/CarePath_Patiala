import type { GuidanceResult } from '../../types/api'

// The guidance RESULT (not the typed symptom text) is kept for this browser tab only, so the
// results page survives a refresh. It is never sent in a URL and is cleared when the tab closes.
const KEY = 'carepath.guidance.result'

export function saveGuidance(result: GuidanceResult): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(result))
  } catch {
    /* storage unavailable: results page falls back to router state */
  }
}

export function loadGuidance(): GuidanceResult | null {
  try {
    const raw = sessionStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as GuidanceResult) : null
  } catch {
    return null
  }
}

export function clearGuidance(): void {
  try {
    sessionStorage.removeItem(KEY)
  } catch {
    /* ignore */
  }
}
