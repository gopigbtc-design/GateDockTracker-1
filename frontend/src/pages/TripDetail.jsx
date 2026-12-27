import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft, Ban, CalendarPlus, CheckCircle2, Circle, DoorOpen, ExternalLink, LogIn, MapPin, Pencil, PlayCircle,
  Printer, Send, StopCircle, Truck,
} from 'lucide-react'
import { api, blobUrl } from '../lib/api'
import { can, useApp } from '../lib/app'
import { EVENT_LABEL, fmtDateTime, fmtMin, fromLocalInput, toLocalInput } from '../lib/format'
import { Field, Modal, PageHead, Spinner, StatusBadge, useInterval, useToast } from '../lib/ui'

const STEPS = [
  ['registered', 'Registered', Truck, 'created_at'], ['gate_in', 'Gate entry', LogIn, 'gate_in_at'],
  ['dock_start', 'Dock start', PlayCircle, 'dock_start_at'], ['dock_end', 'Dock end', StopCircle, 'dock_end_at'],
  ['gate_out', 'Gate exit', DoorOpen, 'gate_out_at'],
]

export default function TripDetail() {
  const { id } = useParams()
  const { user } = useApp()
  const nav = useNavigate()
  const toast = useToast()
  const [t, setT] = useState(null)
  const [err, setErr] = useState('')
  const [qr, setQr] = useState(null)
  const [modal, setModal] = useState(null)
  const [reason, setReason] = useState('')
  const [until, setUntil] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try { setT(await api(`/api/trips/${id}`)); setErr('') } catch (e) { setErr(e.message) }
  }, [id])
  useEffect(() => { load() }, [load])
  useInterval(load, 20000)
  useEffect(() => {
    let url
    blobUrl(`/api/trips/${id}/qr.png`).then((u) => { url = u; setQr(u) }).catch(() => {})
    return () => url && URL.revokeObjectURL(url)
  }, [id])

  if (!t) return err ? <div className="alert alert-error">{err}</div> : <Spinner />
  const office = can.register(user.role)
  const doneIdx = t.gate_out_at ? 4 : t.dock_end_at ? 3 : t.dock_start_at ? 2 : t.gate_in_at ? 1 : 0

  const act = async (fn, msg) => {
    setBusy(true)
    try { await fn(); toast(msg); setModal(null); load() } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <>
      <PageHead title={<span className="row" style={{ gap: 12 }}>{t.vehicle_no} <StatusBadge status={t.status} /></span>}
        subtitle={`Ref ${t.ref_no} · ${t.transporter || 'No transporter'} · ${t.purpose}`}
        back={<button className="icon-btn" aria-label="Back" onClick={() => (window.history.length > 1 ? nav(-1) : nav('/trips'))}><ArrowLeft size={20} /></button>}
        actions={<>
          {t.gps_url && <a className="btn teal" href={t.gps_url} target="_blank" rel="noopener noreferrer" data-testid="gps-link"><MapPin size={16} /> Track vehicle (GPS) <ExternalLink size={14} /></a>}
          {can.view(user.role) && <Link className="btn ghost" to={`/trips/${t.id}/pass`}><Printer size={16} /> Gate pass</Link>}
          {office && t.status === 'registered' && <>
            <button className="btn ghost" onClick={() => act(() => api(`/api/trips/${t.id}/resend`, { method: 'POST' }), 'Gate pass sent again')} disabled={busy}><Send size={16} /> Resend</button>
            <button className="btn ghost" onClick={() => { setUntil(toLocalInput(t.valid_until)); setModal('extend') }}><CalendarPlus size={16} /> Extend</button>
          </>}
          {office && ['registered', 'inside', 'docking', 'docked'].includes(t.status) && <Link className="btn ghost" to={`/trips/${t.id}/edit`}><Pencil size={16} /> Edit</Link>}
          {office && t.status === 'registered' && <button className="btn danger" onClick={() => { setReason(''); setModal('cancel') }}><Ban size={16} /> Cancel pass</button>}
        </>} />

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="stepper">
          {STEPS.map(([k, label, Icon, field], i) => (
            <div key={k} className={`step ${t[field] && (i <= doneIdx) ? 'done' : ''} ${i === doneIdx + 1 && !['cancelled', 'expired'].includes(t.status) ? 'now' : ''}`}>
              <div className="c"><Icon size={18} /></div><b>{label}</b><span>{t[field] ? fmtDateTime(t[field]) : '—'}</span>
            </div>
          ))}
        </div>
        <div className="durations" style={{ padding: '0 18px 18px' }}>
          <div className="dur"><b>{fmtMin(t.waiting_min)}</b><span>Waiting (gate in → dock)</span></div>
          <div className="dur"><b>{fmtMin(t.dock_min)}</b><span>Dock time</span></div>
          <div className="dur"><b>{fmtMin(t.post_dock_min)}</b><span>Post-dock (dock end → exit)</span></div>
          <div className="dur"><b>{fmtMin(t.total_min)}</b><span>Total turnaround</span></div>
        </div>
      </div>

      <div className="grid g-main">
        <div className="stack">
          <div className="card">
            <div className="card-head"><h2>Registration details</h2></div>
            <dl className="kv card-pad">
              <dt>Vehicle number</dt><dd className="veh">{t.vehicle_no}</dd>
              <dt>Vehicle type</dt><dd>{t.vehicle_type || '—'}</dd>
              <dt>Transporter</dt><dd>{t.transporter || '—'}</dd>
              <dt>Driver</dt><dd>{t.driver_name}</dd>
              <dt>Mobile</dt><dd><a href={`tel:${t.driver_mobile}`}>{t.driver_mobile}</a></dd>
              <dt>Email</dt><dd>{t.driver_email || '—'}</dd>
              <dt>Purpose</dt><dd>{t.purpose}</dd>
              <dt>Expected arrival</dt><dd>{fmtDateTime(t.expected_arrival)}</dd>
              <dt>Pass valid till</dt><dd>{fmtDateTime(t.valid_until)}</dd>
              <dt>PO / Invoice</dt><dd>{t.po_ref || '—'}</dd>
              <dt>Dock</dt><dd>{t.dock ? `${t.dock.code} · ${t.dock.name}` : '—'}</dd>
              <dt>GPS tracking</dt><dd>{t.gps_url ? <a href={t.gps_url} target="_blank" rel="noopener noreferrer">{t.gps_url.length > 60 ? t.gps_url.slice(0, 60) + '…' : t.gps_url} <ExternalLink size={12} /></a> : '—'}</dd>
              <dt>Remarks</dt><dd style={{ whiteSpace: 'pre-wrap' }}>{t.remarks || '—'}</dd>
              {t.cancel_reason && <><dt>Cancel reason</dt><dd>{t.cancel_reason}</dd></>}
            </dl>
          </div>
          <div className="card">
            <div className="card-head"><h2>Gate pass delivery</h2><span className="muted small">Channels: {t.notify_channels.join(', ') || 'none'}</span></div>
            {t.notifications?.length ? (
              <div className="table-wrap"><table className="tbl responsive">
                <thead><tr><th>Time</th><th>Channel</th><th>Recipient</th><th>Status</th><th>Detail</th></tr></thead>
                <tbody>{t.notifications.map((n, i) => (
                  <tr key={i}><td data-label="Time">{fmtDateTime(n.at)}</td><td data-label="Channel" style={{ textTransform: 'capitalize' }}>{n.channel}</td><td data-label="Recipient">{n.recipient}</td>
                    <td data-label="Status"><span className={`badge ${n.status === 'sent' ? 'tone-green' : 'tone-amber'}`}>{n.status}</span></td><td data-label="Detail" className="muted small">{n.detail}</td></tr>
                ))}</tbody>
              </table></div>
            ) : <p className="card-pad muted">No delivery attempts recorded yet.</p>}
          </div>
        </div>
        <div className="stack">
          <div className="qr-box">
            <span className="small" style={{ opacity: .85, letterSpacing: 1 }}>GATE ENTRY PASS</span>
            {qr ? <img src={qr} alt={`QR code for gate code ${t.code}`} /> : <div style={{ width: 170, height: 170 }} />}
            <span className="code-big">{t.code}</span>
            <span className="small" style={{ opacity: .85 }}>Scan the QR or key in the 4-digit code at every point</span>
          </div>
          <div className="card">
            <div className="card-head"><h2>Activity timeline</h2></div>
            <ul className="timeline card-pad">
              {t.events.map((e, i) => (
                <li key={i}>
                  <span className={`dot ${['gate_in', 'dock_start', 'dock_end', 'gate_out', 'registered'].includes(e.event) ? 'done' : ''}`}>
                    {['gate_in', 'dock_start', 'dock_end', 'gate_out', 'registered'].includes(e.event) ? <CheckCircle2 size={13} /> : <Circle size={10} />}
                  </span>
                  <b>{EVENT_LABEL[e.event] || e.event}</b>
                  <span>{fmtDateTime(e.at)} · {e.user}{e.source && e.source !== 'web' ? ` · ${e.source}` : ''}{e.note ? ` · ${e.note}` : ''}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {modal === 'cancel' && (
        <Modal title="Cancel gate pass" onClose={() => setModal(null)} footer={<>
          <button className="btn ghost" onClick={() => setModal(null)}>Keep pass</button>
          <button className="btn danger" disabled={busy || reason.trim().length < 2} onClick={() => act(() => api(`/api/trips/${t.id}/cancel`, { method: 'POST', body: { reason } }), 'Gate pass cancelled')}>Cancel pass</button>
        </>}>
          <p className="muted" style={{ marginBottom: 12 }}>The gate code {t.code} will stop working immediately.</p>
          <Field label="Reason" required><input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Vehicle not coming today" /></Field>
        </Modal>
      )}
      {modal === 'extend' && (
        <Modal title="Extend pass validity" onClose={() => setModal(null)} footer={<>
          <button className="btn ghost" onClick={() => setModal(null)}>Close</button>
          <button className="btn primary" disabled={busy || !until} onClick={() => act(() => api(`/api/trips/${t.id}/extend`, { method: 'POST', body: { valid_until: fromLocalInput(until) } }), 'Validity extended')}>Save</button>
        </>}>
          <Field label="Valid till" required><input type="datetime-local" value={until} onChange={(e) => setUntil(e.target.value)} /></Field>
        </Modal>
      )}
    </>
  )
}
