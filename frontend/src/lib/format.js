export const tzOffset = () => -new Date().getTimezoneOffset()

const dtf = new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: true })
const df = new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
const tf = new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true })

export const fmtDateTime = (s) => (s ? dtf.format(new Date(s)) : '—')
export const fmtDate = (s) => (s ? df.format(new Date(s)) : '—')
export const fmtTime = (s) => (s ? tf.format(new Date(s)) : '—')

export function fmtMin(m) {
  if (m === null || m === undefined || m === '') return '—'
  m = Math.round(m)
  if (m < 60) return `${m} min`
  const h = Math.floor(m / 60)
  const r = m % 60
  return r ? `${h} h ${r} m` : `${h} h`
}

export function since(iso, now = Date.now()) {
  if (!iso) return null
  return Math.max(0, Math.floor((now - new Date(iso).getTime()) / 60000))
}

export const todayISO = () => {
  const d = new Date()
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 10)
}

export const daysAgoISO = (n) => {
  const d = new Date(Date.now() - n * 86400000)
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 10)
}

// value for <input type="datetime-local"> from ISO / Date
export function toLocalInput(v) {
  if (!v) return ''
  const d = new Date(v)
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 16)
}
export const fromLocalInput = (s) => (s ? new Date(s).toISOString() : null)

export const STATUS = {
  registered: { label: 'Registered', tone: 'blue' },
  inside: { label: 'Inside · Waiting', tone: 'amber' },
  docking: { label: 'At Dock', tone: 'teal' },
  docked: { label: 'Dock Done', tone: 'violet' },
  exited: { label: 'Exited', tone: 'green' },
  cancelled: { label: 'Cancelled', tone: 'grey' },
  expired: { label: 'Expired', tone: 'red' },
}

export const ROLE_LABEL = {
  owner: 'Owner', admin: 'Administrator', operator: 'Logistics Operator', security: 'Security', dock: 'Dock Staff',
  viewer: 'Viewer',
}

export const EVENT_LABEL = {
  registered: 'Registered · gate pass issued', gate_in: 'Gate entry', dock_start: 'Docking started',
  dock_end: 'Docking ended', gate_out: 'Gate exit', cancelled: 'Cancelled', expired: 'Pass expired',
  updated: 'Details updated', pass_resent: 'Gate pass re-sent', validity_extended: 'Validity extended',
}
