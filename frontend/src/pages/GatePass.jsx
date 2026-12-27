import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Printer } from 'lucide-react'
import { api, blobUrl } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { Spinner } from '../lib/ui'

export default function GatePass() {
  const { id } = useParams()
  const { config } = useApp()
  const [t, setT] = useState(null)
  const [qr, setQr] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    api(`/api/trips/${id}`).then(setT).catch((e) => setErr(e.message))
    let u
    blobUrl(`/api/trips/${id}/qr.png`).then((x) => { u = x; setQr(x) }).catch(() => {})
    return () => u && URL.revokeObjectURL(u)
  }, [id])
  if (!t) return err ? <div className="alert alert-error" style={{ margin: 20 }}>{err}</div> : <Spinner />
  return (
    <div style={{ padding: 20, minHeight: '100%', background: 'var(--bg)' }}>
      <div className="row no-print" style={{ maxWidth: 420, margin: '0 auto 14px', justifyContent: 'space-between' }}>
        <Link to={`/trips/${id}`} className="btn ghost"><ArrowLeft size={16} /> Back</Link>
        <button className="btn primary" onClick={() => window.print()}><Printer size={16} /> Print</button>
      </div>
      <div className="pass">
        <div className="pass-head">
          <img src={config?.logos?.client} alt="" /><div style={{ marginTop: 10, fontWeight: 600, letterSpacing: 1 }}>GATE ENTRY PASS</div>
          <div className="small" style={{ opacity: .85 }}>{config?.company_name}</div>
        </div>
        <div className="pass-body">
          {qr && <img className="qr" src={qr} alt="QR code" />}
          <div className="code-big" style={{ margin: '6px 0 14px' }}>{t.code}</div>
          <dl className="kv" style={{ textAlign: 'left' }}>
            <dt>Ref no</dt><dd>{t.ref_no}</dd>
            <dt>Vehicle</dt><dd className="veh">{t.vehicle_no}</dd>
            <dt>Driver</dt><dd>{t.driver_name}</dd>
            <dt>Mobile</dt><dd>{t.driver_mobile}</dd>
            <dt>Transporter</dt><dd>{t.transporter || '—'}</dd>
            <dt>Purpose</dt><dd>{t.purpose}</dd>
            <dt>Valid till</dt><dd>{fmtDateTime(t.valid_until)}</dd>
          </dl>
          <p className="muted small" style={{ marginTop: 14 }}>Show this QR code or tell the 4-digit code at the security gate and at the dock.</p>
        </div>
      </div>
    </div>
  )
}
