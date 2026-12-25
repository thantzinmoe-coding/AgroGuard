import { API_BASE_URL } from '../api.js'

export const TOKEN_KEY = 'agroguard_token'
export const REFRESH_TOKEN_KEY = 'agroguard_refresh_token'
export const USER_KEY = 'agroguard_user'
export const SESSION_EVENT = 'agroguard:session'

let refreshInFlight = null

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || ''
  } catch {
    return ''
  }
}

export function getRefreshToken() {
  try {
    return localStorage.getItem(REFRESH_TOKEN_KEY) || ''
  } catch {
    return ''
  }
}

export function getCachedUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function setSession(token, user = null, refreshToken = undefined) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token)
      if (typeof refreshToken === 'string') {
        if (refreshToken) localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken)
        else localStorage.removeItem(REFRESH_TOKEN_KEY)
      }
      if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
    } else {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(REFRESH_TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
    }
  } catch {
    /* storage blocked: session lives in memory for this visit */
  }
  window.dispatchEvent(new Event(SESSION_EVENT))
}

export function updateCachedUser(user) {
  try {
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
    else localStorage.removeItem(USER_KEY)
  } catch {
    /* ignore storage write errors */
  }
  window.dispatchEvent(new Event(SESSION_EVENT))
}

export async function refreshSession() {
  if (refreshInFlight) return refreshInFlight

  const refreshToken = getRefreshToken()
  if (!refreshToken) return null

  refreshInFlight = (async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })
      if (!response.ok) {
        if (response.status === 401) {
          setSession('', null, '')
        }
        return null
      }
      const body = await response.json().catch(() => null)
      if (!body?.access_token) return null
      setSession(body.access_token, body.user || getCachedUser(), body.refresh_token || '')
      return body.access_token
    } catch {
      return null
    } finally {
      refreshInFlight = null
    }
  })()

  return refreshInFlight
}

export function logout() {
  const token = getToken()
  const refreshToken = getRefreshToken()
  setSession('', null, '')

  if (token) {
    fetch(`${API_BASE_URL}/auth/logout`, {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ refresh_token: refreshToken || null }),
      keepalive: true,
    }).catch(() => {
      /* local session is already cleared; ignore network errors during sign-out */
    })
  }
}

export async function logoutAll() {
  const token = getToken()
  if (token) {
    try {
      await fetch(`${API_BASE_URL}/auth/logout-all`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
        },
        keepalive: true,
      })
    } catch {
      /* clear local session even if server is unreachable */
    }
  }
  setSession('', null, '')
}

function buildAuthInit(init, token) {
  return {
    ...init,
    headers: {
      ...(init.body && !(init.body instanceof FormData) ? { 'content-type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers || {}),
    },
  }
}

export async function authFetch(path, init = {}) {
  const token = getToken()
  let response = await fetch(`${API_BASE_URL}${path}`, buildAuthInit(init, token))

  if (
    response.status === 401 &&
    getRefreshToken() &&
    path !== '/auth/refresh' &&
    path !== '/auth/logout' &&
    path !== '/auth/logout-all'
  ) {
    const rotated = await refreshSession()
    if (rotated) {
      response = await fetch(`${API_BASE_URL}${path}`, buildAuthInit(init, rotated))
    }
  }

  return response
}

function extractErrorDetail(body, status, fallback) {
  if (typeof body?.detail === 'string' && body.detail.trim()) return body.detail
  if (Array.isArray(body?.detail) && body.detail.length > 0) {
    const first = body.detail[0]
    if (typeof first?.msg === 'string') {
      const loc = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : null
      return loc ? `${loc}: ${first.msg}` : first.msg
    }
  }
  if (status >= 500) {
    return 'Server error. Check that the AgroGuard API, PostgreSQL, and Redis are running.'
  }
  return fallback || `Request failed (HTTP ${status}).`
}

async function postJson(path, payload, { auth = false, fallbackError } = {}) {
  let response
  try {
    response = auth
      ? await authFetch(path, { method: 'POST', body: JSON.stringify(payload) })
      : await fetch(`${API_BASE_URL}${path}`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify(payload),
        })
  } catch {
    throw new Error('Cannot reach the AgroGuard API. Check that it is running.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(extractErrorDetail(body, response.status, fallbackError))
  }
  return body
}

export async function signup({ displayName, email, password }) {
  const body = await postJson(
    '/auth/signup',
    { display_name: displayName, email, password },
    { fallbackError: 'Could not create account.' },
  )
  setSession(body.access_token, body.user, body.refresh_token || '')
  return body
}

export async function login({ email, password }) {
  const body = await postJson(
    '/auth/login',
    { email, password },
    { fallbackError: 'Sign-in failed.' },
  )
  setSession(body.access_token, body.user, body.refresh_token || '')
  return body
}

export async function fetchProfile() {
  if (!getToken()) return { ok: false, unauthorized: true, user: null }
  let response
  try {
    response = await authFetch('/me')
  } catch {
    return { ok: false, unauthorized: false, user: null }
  }
  if (response.status === 401) {
    return { ok: false, unauthorized: true, user: null }
  }
  if (!response.ok) {
    return { ok: false, unauthorized: false, user: null }
  }
  const user = await response.json().catch(() => null)
  if (user) updateCachedUser(user)
  return { ok: Boolean(user), unauthorized: false, user }
}

export async function updateProfile(payload) {
  let response
  try {
    response = await authFetch('/me', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  } catch {
    throw new Error('Cannot reach the AgroGuard API. Check that it is running.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(extractErrorDetail(body, response.status, 'Could not update profile.'))
  }
  updateCachedUser(body)
  return body
}

export async function changePassword({ currentPassword, newPassword }) {
  const body = await postJson(
    '/me/change-password',
    { current_password: currentPassword, new_password: newPassword },
    { auth: true, fallbackError: 'Could not change password.' },
  )
  if (body?.access_token) {
    setSession(body.access_token, getCachedUser(), body.refresh_token || '')
  }
  return body
}
