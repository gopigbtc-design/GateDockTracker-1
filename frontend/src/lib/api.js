// Small fetch wrapper: JSON, bearer token, friendly errors, 401/402 handling.
const TOKEN_KEY = 'gdt.token'
const USER_KEY = 'gdt.user'

export const auth = {
  get token() { try { return localStorage.getItem(TOKEN_KEY) } catch { return null } },
  get user() { try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null') } catch { return null } },
  set(token, user) {
    try { localStorage.setItem(TOKEN_KEY, token); localStorage.setItem(USER_KEY, JSON.stringify(user)) } catch { /* private mode */ }
  },
  setUser(user) { try { localStorage.setItem(USER_KEY, JSON.stringify(user)) } catch { /* ignore */ } },
  clear() { try { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY) } catch { /* ignore */ } },
}

const listeners = { unauthorized: new Set(), license: new Set() }
export function on(evt, fn) { listeners[evt].add(fn); return () => listeners[evt].delete(fn) }

export class ApiError extends Error {
  constructor(message, status, data) { super(message); this.status = status; this.data = data }
}

function errorMessage(data, status) {
  if (!data) return status >= 500 ? 'Server error. Please try again.' : `Request failed (${status})`
  const d = data.detail
  if (typeof d === 'string') return d
  if (d && typeof d === 'object' && d.message) return d.message
  if (Array.isArray(d)) return d.map(x => x.msg).join('; ')
  return `Request failed (${status})`
}

export async function api(path, { method = 'GET', body, form, raw, signal } = {}) {
  const headers = {}
  const token = auth.token
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  let res
  try {
    res = await fetch(path, { method, headers, body: payload, signal })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError('Cannot reach the server. Check the network connection.', 0)
  }
  if (raw && res.ok) return res
  let data = null
  const ct = res.headers.get('content-type') || ''
  if (ct.includes('application/json')) { try { data = await res.json() } catch { data = null } }
  if (!res.ok) {
    if (res.status === 401 && token && !path.startsWith('/api/auth/login')) listeners.unauthorized.forEach(f => f())
    if (res.status === 402) listeners.license.forEach(f => f(data))
    throw new ApiError(errorMessage(data, res.status), res.status, data)
  }
  return data
}

export async function download(path, fallbackName) {
  const res = await api(path, { raw: true })
  const blob = await res.blob()
  const cd = res.headers.get('content-disposition') || ''
  const m = cd.match(/filename="?([^";]+)"?/)
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = m ? m[1] : fallbackName
  document.body.appendChild(a)
  a.click()
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove() }, 1000)
}

export async function blobUrl(path) {
  const res = await api(path, { raw: true })
  return URL.createObjectURL(await res.blob())
}

export const qs = (o) => {
  const p = new URLSearchParams()
  Object.entries(o).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') p.set(k, v) })
  const s = p.toString()
  return s ? `?${s}` : ''
}
