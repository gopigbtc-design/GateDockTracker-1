import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, Delete, DoorOpen, LogIn, PlayCircle, RotateCcw, ScanLine, StopCircle, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtMin, fmtTime } from '../lib/format'
import { Alert, Empty, PageHead, StatusBadge, useInterval, useToast } from '../lib/ui'

const ACTION_ICON = { gate_in: LogIn, dock_start: PlayCircle, dock_end: StopCircle, gate_out: DoorOpen }

export default function Scan() {
  const { user } = useApp()
  const toast = useToast()
  const [code, setCode] = useState('')
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [docks, setDocks] = useState([])
  const [dockId, setDockId] = useState(user.default_dock_id || null)
  const [today, setToday] = useState(null)
  const inputRef = useRef(null)
  const isSecurity = user.role === 'security'

  const loadToday = useCallback(() => api('/api/scan/today').then(setToday).catch(() => {}), [])
  const loadDocks = useCallback(() => api('/api/scan/docks').then(setDocks).catch(() => {}), [])
  useEffect(() => { loadToday(); if (!isSecurity) loadDocks() }, [loadToday, loadDocks, isSecurity])
  useInterval(() => { loadToday(); if (!isSecurity) loadDocks() }, 20000)

  const focus = () => setTimeout(() => inputRef.current?.focus(), 50)
  const reset = () => { setCode(''); setRes(null); setError(''); focus() }

  const lookup = async (raw) => {
    const c = (raw ?? code).replace(/\D/g, '').slice(-4)
    if (c.length !== 4) { setError('Enter the 4-digit gate code.'); return }
    setBusy(true); setError(''); setRes(null)
    try {
      const r = await api('/api/scan/lookup', { method: 'POST', body: { code: c } })
      setRes(r); setCode(c)
      if (r.trip.dock && !dockId) setDockId(r.trip.dock.id)
    } catch (e) { setError(e.message); setCode('') } finally { setBusy(false) }
  }

  const doAction = async () => {
    if (!res?.next_action) return
    if (res.next_action === 'dock_start' && !dockId) { setError('Select the dock first.'); return }
    setBusy(true); setError('')
    try {
      const r = await api('/api/scan/action', { method: 'POST', body: { code: res.trip.code, action: res.next_action, dock_id: dockId, source: 'web' } })
      toast(`${res.next_label} — ${r.trip.vehicle_no} at ${fmtTime(new Date().toISOString())}`)
      setRes({ ...r, done: true })
      loadToday(); loadDocks()
      setCode(''); focus()
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const key = (k) => {
    if (k === 'del') setCode((c) => c.slice(0, -1))
    else if (k === 'clr') reset()
    else { const n = (code + k).slice(0, 4); setCode(n); if (n.length === 4) lookup(n) }
  }
  const t = res?.trip
  const ActIcon = ACTION_ICON[res?.next_action] || CheckCircle2

  return (
    <div className="scan-wrap">
      <PageHead title={isSecurity ? 'Gate Entry' : user.role === 'dock' ? 'Dock Station' : 'Scan Console'}
        subtitle={isSecurity ? 'Scan the QR code or key in the 4-digit code to log gate entry.' : 'Scan the pass to start docking, end docking or mark gate exit.'} />
      <div className="scan-hero">
        <h2 className="row"><ScanLine size={20} /> Scan QR or enter gate code</h2>
        <form className="scan-input" onSubmit={(e) => { e.preventDefault(); lookup() }}>
          <input ref={inputRef} autoFocus inputMode="numeric" autoComplete="off" value={code} maxLength={64} aria-label="Gate code"
            onChange={(e) => { const v = e.target.value; const d = v.replace(/\D/g, '').slice(-4); setCode(d); if (d.length === 4 && !busy) lookup(d) }}
            placeholder="4-digit code" data-testid="scan-input" />
          <button className="btn" type="submit" disabled={busy} data-testid="scan-verify">Verify</button>
        </form>
        <div className="keypad">
          {['1', '2', '3', '4', '5', '6', '7', '8', '9', 'clr', '0', 'del'].map((k) => (
            <button key={k} type="button" onClick={() => key(k)} aria-label={k === 'del' ? 'Delete' : k === 'clr' ? 'Clear' : k}>
              {k === 'del' ? <Delete size={22} /> : k === 'clr' ? <RotateCcw size={20} /> : k}
            </button>
          ))}
        </div>
        <p className="small" style={{ opacity: .8, marginTop: 10 }}>A USB / Bluetooth / built-in barcode scanner types the code into the box automatically.</p>
      </div>

      {error && <div style={{ marginTop: 14 }}><Alert tone="error">{error}</Alert></div>}

      {t && (
        <div className="card result">
          <div className="result-head">
            <div className={`result-ic ${res.done || res.next_action ? 'ok' : 'bad'}`}>{res.done || res.next_action ? <CheckCircle2 size={26} /> : <XCircle size={26} />}</div>
            <div className="grow">
              <b style={{ fontSize: 17 }}>{res.done ? `${res.message}` : res.message}</b>
              <div className="muted small">{res.hint || `Gate code ${t.code} · Ref ${t.ref_no}`}</div>
            </div>
            <StatusBadge status={t.status} />
          </div>
          <dl className="kv card-pad">
            <dt>Vehicle</dt><dd className="veh" style={{ fontSize: 17 }}>{t.vehicle_no}</dd>
            <dt>Driver</dt><dd>{t.driver_name} · {t.driver_mobile}</dd>
            <dt>Transporter</dt><dd>{t.transporter || '—'}</dd>
            <dt>Purpose</dt><dd>{t.purpose}{t.po_ref ? ` · ${t.po_ref}` : ''}</dd>
            {t.gate_in_at && <><dt>Gate entry</dt><dd>{fmtTime(t.gate_in_at)} · waiting {fmtMin(t.waiting_min)}</dd></>}
            {t.dock_start_at && <><dt>Docking</dt><dd>{t.dock?.code} · started {fmtTime(t.dock_start_at)} · {fmtMin(t.dock_min)}</dd></>}
            {t.gate_out_at && <><dt>Gate exit</dt><dd>{fmtTime(t.gate_out_at)} · total {fmtMin(t.total_min)}</dd></>}
          </dl>
          {res.next_action === 'dock_start' && (
            <div className="card-pad" style={{ paddingTop: 0 }}>
              <div className="field-label" style={{ marginBottom: 8 }}>Select dock</div>
              {docks.length === 0 ? <Alert tone="warn">No docks are set up. Ask the administrator to add docks.</Alert> : (
                <div className="dock-pick">
                  {docks.map((d) => (
                    <button key={d.id} type="button" className={dockId === d.id ? 'on' : ''} disabled={!!d.occupied_by} onClick={() => setDockId(d.id)} data-testid={`dock-${d.code}`}>
                      {d.code}<small>{d.occupied_by ? d.occupied_by : 'Free'}</small>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
          <div className="card-pad row" style={{ borderTop: '1px solid var(--line)' }}>
            {res.next_action && !res.done ? (
              <button className="btn primary lg grow" onClick={doAction} disabled={busy} data-testid="scan-action"><ActIcon size={20} /> {res.next_label}</button>
            ) : res.done && res.next_action ? (
              <button className="btn primary lg grow" onClick={() => setRes({ ...res, done: false })} data-testid="scan-next"><ActIcon size={20} /> Next: {res.next_label}</button>
            ) : null}
            <button className="btn ghost lg" onClick={reset} data-testid="scan-new">New scan</button>
          </div>
        </div>
      )}

      <div className="card" style={{ marginTop: 16 }}>
        <div className="card-head"><h2>{isSecurity ? "Today's gate entries" : 'Vehicles on site'}</h2>
          {today && <div className="row small muted">{Object.entries(today.counts).map(([k, v]) => <span key={k} className="chip">{k.replace(/_/g, ' ')}: {v}</span>)}</div>}
        </div>
        {!today ? null : (isSecurity ? today.done : today.on_site).length === 0 ? <Empty title="Nothing yet today" /> : (
          <div className="table-wrap"><table className="tbl responsive">
            <thead><tr><th>Vehicle</th><th>Status</th><th>{isSecurity ? 'Gate in' : 'Dock'}</th><th className="num">{isSecurity ? 'Driver' : 'Time on site'}</th></tr></thead>
            <tbody>{(isSecurity ? today.done : today.on_site).map((x) => (
              <tr key={x.id} className="link" onClick={() => lookup(x.code)}>
                <td data-label="Vehicle"><span className="veh">{x.vehicle_no}</span></td>
                <td data-label="Status"><StatusBadge status={x.status} /></td>
                <td data-label={isSecurity ? 'Gate in' : 'Dock'}>{isSecurity ? fmtTime(x.gate_in_at) : x.dock?.code || '—'}</td>
                <td data-label={isSecurity ? 'Driver' : 'Time on site'} className="num">{isSecurity ? x.driver_name : fmtMin(x.total_min)}</td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </div>
    </div>
  )
}
