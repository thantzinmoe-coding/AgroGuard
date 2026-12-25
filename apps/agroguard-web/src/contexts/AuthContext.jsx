import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import {
  SESSION_EVENT,
  fetchProfile,
  getCachedUser,
  getToken,
  logout as clearSession,
  logoutAll as revokeAllSessions,
  setSession,
  updateCachedUser,
} from '../lib/session.js'

const AuthContext = createContext(null)

export function userInitials(user) {
  const source = (user?.display_name || user?.email || 'U').trim()
  const parts = source.split(/\s+/).filter(Boolean)
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase()
  }
  return source.slice(0, 2).toUpperCase()
}

export function AuthProvider({ children }) {
  const [token, setTokenState] = useState(() => getToken())
  const [user, setUser] = useState(() => (getToken() ? getCachedUser() : null))
  const [loading, setLoading] = useState(() => Boolean(getToken()) && !getCachedUser())

  const refreshUser = useCallback(async () => {
    const activeToken = getToken()
    if (!activeToken) {
      setTokenState('')
      setUser(null)
      setLoading(false)
      return null
    }
    const result = await fetchProfile()
    if (result.unauthorized) {
      clearSession()
      setTokenState('')
      setUser(null)
      setLoading(false)
      return null
    }
    if (result.ok && result.user) {
      setUser(result.user)
    }
    setLoading(false)
    return result.user
  }, [])

  useEffect(() => {
    if (token) {
      refreshUser()
    } else {
      setUser(null)
      setLoading(false)
    }
  }, [token, refreshUser])

  useEffect(() => {
    const syncFromStorage = () => {
      const nextToken = getToken()
      const nextUser = nextToken ? getCachedUser() : null
      setTokenState(nextToken)
      setUser(nextUser)
      if (!nextToken) setLoading(false)
    }
    window.addEventListener(SESSION_EVENT, syncFromStorage)
    window.addEventListener('storage', syncFromStorage)
    return () => {
      window.removeEventListener(SESSION_EVENT, syncFromStorage)
      window.removeEventListener('storage', syncFromStorage)
    }
  }, [])

  const setAuthenticatedSession = useCallback((nextToken, nextUser, nextRefreshToken = undefined) => {
    setSession(nextToken, nextUser, nextRefreshToken)
    setTokenState(nextToken)
    setUser(nextUser)
    setLoading(false)
  }, [])

  const updateUser = useCallback((nextUser) => {
    updateCachedUser(nextUser)
    setUser(nextUser)
  }, [])

  const signOut = useCallback(() => {
    clearSession()
    setTokenState('')
    setUser(null)
    setLoading(false)
  }, [])

  const signOutAll = useCallback(async () => {
    await revokeAllSessions()
    setTokenState('')
    setUser(null)
    setLoading(false)
  }, [])

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        isAuthenticated: Boolean(token),
        loading,
        refreshUser,
        setAuthenticatedSession,
        updateUser,
        signOut,
        signOutAll,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider')
  }
  return ctx
}
