const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

const TOKEN_STORAGE_KEY = 'creamos_access_token'
const USER_STORAGE_KEY = 'creamos_user'

export function getStoredAuth() {
  try {
    const token = localStorage.getItem(TOKEN_STORAGE_KEY)
    const rawUser = localStorage.getItem(USER_STORAGE_KEY)
    if (!token || !rawUser) return null
    return { token, user: JSON.parse(rawUser) }
  } catch {
    return null
  }
}

export function saveAuth(authData) {
  localStorage.setItem(TOKEN_STORAGE_KEY, authData.access_token)
  localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(authData.user))
  return { token: authData.access_token, user: authData.user }
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_STORAGE_KEY)
  localStorage.removeItem(USER_STORAGE_KEY)
}

async function parseErrorMessage(response) {
  try {
    const body = await response.json()
    if (Array.isArray(body.detail)) {
      return body.detail.map((d) => d.msg).join(', ')
    }
    return body.detail || `Request failed (${response.status})`
  } catch {
    return `Request failed (${response.status})`
  }
}

export async function loginUser(email, password) {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  return saveAuth(await response.json())
}

export async function registerUser(name, email, password) {
  const response = await fetch(`${API_BASE_URL}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  return saveAuth(await response.json())
}

export async function startDemoSandbox() {
  const response = await fetch(`${API_BASE_URL}/auth/demo-sandbox`, {
    method: 'POST',
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response))
  }

  return saveAuth(await response.json())
}

function buildUrl(endpoint, params) {
  const url = new URL(`${API_BASE_URL}${endpoint}`)
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value))
      }
    })
  }
  return url.toString()
}

export async function apiRequest(
  endpoint,
  { method = 'GET', body, params } = {}
) {
  const auth = getStoredAuth()
  const headers = {}

  if (auth?.token) {
    headers.Authorization = `Bearer ${auth.token}`
  }
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  const response = await fetch(buildUrl(endpoint, params), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (response.status === 401) {
    clearAuth()
    const error = new Error('Session expired. Please sign in again.')
    error.status = 401
    throw error
  }

  if (!response.ok) {
    const error = new Error(await parseErrorMessage(response))
    error.status = response.status
    throw error
  }

  return response.json()
}

export function fetchAnalytics(endpoint, params) {
  return apiRequest(endpoint, { params })
}
