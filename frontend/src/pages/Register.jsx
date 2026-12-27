import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, ExternalLink, Mail, MapPin, Save, Send } from 'lucide-react'
import { api } from '../lib/api'
import { fromLocalInput, toLocalInput } from '../lib/format'
import { Alert, Field, PageHead, Spinner, useToast } from '../lib/ui'

const EMPTY = {
  vehicle_no: '', vehicle_type: '', transporter: '', driver_name: '', driver_mobile: '', driver_email: '',
  purpose: 'Unloading', expected_arrival: '', valid_until: '', po_ref: '', remarks: '', gps_url: '',
  notify_channels: ['email'],
}

export default function Register() {
  const { id } = useParams()
  const edit = Boolean(id)
  const nav = useNavigate()
  const toast = useToast()
  const [f, setF] = useState(EMPTY)
  const [lk, setLk] = useState(null)
  const [errors, setErrors] = useState({})
  const [serverErr, setServerErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState('registered')

  useEffect(() => {
    api('/api/masters/lookups').then((l) => {
      setLk(l)
      if (!edit) {
        const exp = new Date(Date.now() + 30 * 60000)
        const vu = new Date(exp.getTime() + l.default_validity_hours * 3600000)
        setF((x) => ({ ...x, expected_arrival: toLocalInput(exp), valid_until: toLocalInput(vu) }))
      }
    }).catch((e) => setServerErr(e.message))
    if (edit) {
      api(`/api/trips/${id}`).then((t) => {
        setStatus(t.status)
        setF({ ...EMPTY, ...t, expected_arrival: toLocalInput(t.expected_arrival), valid_until: toLocalInput(t.valid_until),
          notify_channels: t.notify_channels })
      }).catch((e) => setServerErr(e.message))
    }
  }, [id, edit])

  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))
  const toggleCh = (c) => setF((x) => ({ ...x, notify_channels: x.notify_channels.includes(c) ? x.notify_channels.filter((y) => y !== c) : [...x.notify_channels, c] }))
  const locked = edit && status !== 'registered'

  const validate = () => {
    const e = {}
    if (f.vehicle_no.replace(/[^A-Za-z0-9]/g, '').length < 4) e.vehicle_no = 'Enter the vehicle number'
    if (f.driver_name.trim().length < 2) e.driver_name = 'Enter the driver name'
    if (!/^\+?[0-9 -]{7,20}$/.test(f.driver_mobile.trim())) e.driver_mobile = 'Enter a valid mobile number'
    if (f.driver_email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.driver_email.trim())) e.driver_email = 'Enter a valid email'
    if (f.gps_url && !/^https?:\/\/\S+$/i.test(f.gps_url.trim())) e.gps_url = 'Must start with http:// or https://'
    if (!f.valid_until) e.valid_until = 'Set the pass validity'
    else if (new Date(f.valid_until) <= new Date()) e.valid_until = 'Validity must be in the future'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const submit = async (ev) => {
    ev.preventDefault()
    setServerErr('')
    if (!validate()) return
    setBusy(true)
    const body = { ...f, expected_arrival: fromLocalInput(f.expected_arrival), valid_until: fromLocalInput(f.valid_until),
      driver_mobile: f.driver_mobile.trim(), gps_url: f.gps_url.trim() }
    ;['id', 'ref_no', 'code', 'status', 'dock', 'events', 'notifications'].forEach((k) => delete body[k])
    try {
      const t = await api(edit ? `/api/trips/${id}` : '/api/trips', { method: edit ? 'PUT' : 'POST', body })
      toast(edit ? 'Changes saved' : `Gate pass ${t.code} issued for ${t.vehicle_no}`)
      nav(`/trips/${t.id}`, { replace: true })
    } catch (e) { setServerErr(e.message) } finally { setBusy(false) }
  }

  if (!lk) return serverErr ? <Alert tone="error">{serverErr}</Alert> : <Spinner />
  return (
    <>
      <PageHead title={edit ? 'Edit Registration' : 'Register Third-Party Vehicle'}
        subtitle={edit ? `Ref ${f.ref_no || ''}` : 'Enter vehicle, driver and trip details. A gate pass with a 4-digit code and QR is issued on save.'}
        back={<Link to={edit ? `/trips/${id}` : '/trips'} className="icon-btn" aria-label="Back"><ArrowLeft size={20} /></Link>} />
      <form className="card card-pad" onSubmit={submit} noValidate>
        {serverErr && <div style={{ marginBottom: 14 }}><Alert tone="error">{serverErr}</Alert></div>}
        {locked && <div style={{ marginBottom: 14 }}><Alert tone="warn">The vehicle has entered the gate. Only remarks, PO reference and GPS tracking URL can be changed.</Alert></div>}
        <div className="form-grid">
          <div className="form-section">Vehicle details</div>
          <Field label="Vehicle number" required error={errors.vehicle_no}>
            <input value={f.vehicle_no} onChange={set('vehicle_no')} placeholder="TN 09 AB 2231" disabled={locked} style={{ textTransform: 'uppercase' }} name="vehicle_no" />
          </Field>
          <Field label="Vehicle type">
            <select value={f.vehicle_type} onChange={set('vehicle_type')} disabled={locked} name="vehicle_type">
              <option value="">Select type</option>
              {lk.vehicle_types.map((v) => <option key={v}>{v}</option>)}
            </select>
          </Field>
          <Field label="Transporter" hint="Pick from the list or type a new name">
            <input list="transporters" value={f.transporter} onChange={set('transporter')} placeholder="Transporter name" disabled={locked} name="transporter" />
            <datalist id="transporters">{lk.transporters.map((t) => <option key={t} value={t} />)}</datalist>
          </Field>

          <div className="form-section">Driver details</div>
          <Field label="Driver name" required error={errors.driver_name}>
            <input value={f.driver_name} onChange={set('driver_name')} placeholder="Full name" disabled={locked} name="driver_name" />
          </Field>
          <Field label="Driver mobile" required error={errors.driver_mobile}>
            <input value={f.driver_mobile} onChange={set('driver_mobile')} placeholder="+91 98400 12345" inputMode="tel" disabled={locked} name="driver_mobile" />
          </Field>
          <Field label="Email" error={errors.driver_email}>
            <input type="email" value={f.driver_email} onChange={set('driver_email')} placeholder="driver@example.com" disabled={locked} name="driver_email" />
          </Field>

          <div className="form-section">Trip details</div>
          <Field label="Purpose">
            <select value={f.purpose} onChange={set('purpose')} disabled={locked} name="purpose">
              {lk.purposes.map((v) => <option key={v}>{v}</option>)}
            </select>
          </Field>
          <Field label="Expected arrival">
            <input type="datetime-local" value={f.expected_arrival} onChange={set('expected_arrival')} disabled={locked} name="expected_arrival" />
          </Field>
          <Field label="Pass valid till" required error={errors.valid_until}>
            <input type="datetime-local" value={f.valid_until} onChange={set('valid_until')} disabled={locked} name="valid_until" />
          </Field>
          <Field label="PO / Invoice reference">
            <input value={f.po_ref} onChange={set('po_ref')} placeholder="PO-45821" name="po_ref" />
          </Field>
          <Field label="GPS tracking URL" className="span-2" error={errors.gps_url}
            hint="Live tracking link from the transporter. It opens in a new tab from the vehicle page.">
            <div className="row" style={{ flexWrap: 'nowrap' }}>
              <div className="input-icon grow"><MapPin size={18} /><input value={f.gps_url} onChange={set('gps_url')} placeholder="https://tracking.example.com/vehicle/TN09AB2231" inputMode="url" name="gps_url" /></div>
              {/^https?:\/\/\S+$/i.test(f.gps_url.trim()) && (
                <a className="btn ghost" href={f.gps_url.trim()} target="_blank" rel="noopener noreferrer" title="Test the link"><ExternalLink size={16} /> Test</a>
              )}
            </div>
          </Field>
          <Field label="Remarks / additional information" className="span-3">
            <textarea value={f.remarks} onChange={set('remarks')} placeholder="Material, number of pallets, special instructions…" name="remarks" />
          </Field>

          {!locked && <>
            <div className="form-section">Gate pass delivery</div>
            <div className="row span-3">
              <label className={`check ${f.notify_channels.includes('email') ? 'on' : ''}`}>
                <input type="checkbox" checked={f.notify_channels.includes('email')} onChange={() => toggleCh('email')} name="send_email" /><Mail size={16} /> Email the gate pass (QR + details) to the driver
              </label>
              <span className="muted small">The gate pass can also be printed or shown from the vehicle page.</span>
            </div>
          </>}
        </div>
        <div className="row" style={{ justifyContent: 'flex-end', marginTop: 22 }}>
          <Link to={edit ? `/trips/${id}` : '/trips'} className="btn ghost">Cancel</Link>
          <button className="btn primary lg" disabled={busy} type="submit" data-testid="save-trip">
            {edit ? <><Save size={18} /> {busy ? 'Saving…' : 'Save changes'}</> : <><Send size={18} /> {busy ? 'Issuing…' : 'Save & Send Gate Pass'}</>}
          </button>
        </div>
      </form>
    </>
  )
}
