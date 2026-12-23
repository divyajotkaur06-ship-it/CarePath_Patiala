import { useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { onUnauthorized, tokenStore } from '../services/api'
import { authApi } from '../services/endpoints'
import type { Me, Role, TokenResponse } from '../types/api'

interface AuthState {
  user: Me | null
  loading: boolean
  login: (email: string, password: string) => Promise<Me>
  register: (body: { full_name: string; email: string; password: string; phone?: string | null }) => Promise<Me>
  logout: () => Promise<void>
  setUser: (user: Me) => void
  hasRole: (...roles: Role[]) => boolean
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<Me | null>(null)
  const [loading, setLoading] = useState<boolean>(() => tokenStore.get() !== null)

  const clearSession = useCallback(() => {
    tokenStore.set(null)
    setUser(null)
    queryClient.clear()
  }, [queryClient])

  useEffect(() => {
    if (!tokenStore.get()) return
    let cancelled = false
    authApi
      .me()
      .then((me) => !cancelled && setUser(me))
      .catch(() => !cancelled && clearSession())
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [clearSession])

  useEffect(() => onUnauthorized(clearSession), [clearSession])

  const accept = useCallback(
    (res: TokenResponse) => {
      queryClient.clear()
      tokenStore.set(res.access_token)
      setUser(res.user)
      return res.user
    },
    [queryClient],
  )

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      login: async (email, password) => accept(await authApi.login(email, password)),
      register: async (body) => accept(await authApi.register(body)),
      logout: async () => {
        try {
          await authApi.logout()
        } catch {
          /* token may already be invalid; clear locally regardless */
        }
        clearSession()
      },
      setUser,
      hasRole: (...roles) => !!user && roles.includes(user.role),
    }),
    [user, loading, accept, clearSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

export function homePathFor(role: Role | undefined): string {
  if (role === 'ADMIN') return '/admin'
  if (role === 'HOSPITAL_STAFF') return '/staff'
  return '/dashboard'
}
