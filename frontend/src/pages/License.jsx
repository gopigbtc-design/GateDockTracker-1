import { useCallback, useEffect, useState } from 'react'
import { BadgeCheck, Copy, Download, FileUp, Globe, KeyRound, Power, RefreshCw, Share2, ShieldAlert, WifiOff } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDate, fmtDateTime } from '../lib/format'
import { Alert, Field, PageHead, Spinner, Tabs, useConfirm, useToast } from '../lib/ui'

const fmtKey = (v, len) => {
  const s = v.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, len)
  return s.match(/.{1,5}/g)?.join('-') || ''
}

export default function License() {
  const { user, loadConfig, setLicenseBlock } = useApp()
  const toast = useToast()
  const confirm = useConfirm()
  const [st, setSt] = useState(null)
  const [tab, setTab] = useState('offline')
  const [key, setKey] = useState('')
  const [ak, setAk] = useState('')
  const [req, setReq] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const owner = user.role === 'owner'

  const load = useCallback(async () => {
    try { setSt(await api('/api/license/status')) } catch (e) { setErr(e.message) }
    if (owner) api('/api/license/request').then(setReq).catch(() => {})
  }, [owner])
  useEffect(() => { load() }, [load])

  const done = (s, msg) => { setSt(s); setKey(''); setAk(''); setErr(''); toast(msg); loadConfig(); setLicenseBlock(null); api('/api/license/request').then(setReq).catch(() => {}) }
  const run = async (fn, msg) => {
    setBusy(true); setErr('')
    try { const s = await fn(); done(s, msg) } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  const copy = async () => {
    try { await navigator.clipboard.writeText(req.code); toast('Activation code copied') } catch {
      const ta = document.createElement('textarea'); ta.value = req.code; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); toast('Activation code copied')
    }
  }
  const save = () => {
    const blob = new Blob([`Activation request code\r\n${req.code}\r\n\r\nLicense key: ${key || '(enter your license key)'}\r\nDevice: ${st?.device_name}\r\nGenerated: ${new Date().toISOString()}\r\n`], { type: 'text/plain' })
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'activation-request.txt'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  }
  const share = async () => {
    const text = `Activation request code: ${req.code}\nLicense key: ${key || ''}`
    if (navigator.share) { try { await navigator.share({ title: 'Activation request', text }) } catch { /* cancelled */ } } else window.location.href = `mailto:?subject=${encodeURIComponent('Activation request')}&body=${encodeURIComponent(text)}`
  }
  const refresh = async () => {
    if (!await confirm({ title: 'Refresh activation code', message: 'Generate a new activation request code? Use this when the vendor says the code was already used, when it is old, or when renewing after expiry.', ok: 'Refresh' })) return
    try { setReq(await api('/api/license/request/refresh', { method: 'POST' })); toast('New activation code generated') } catch (e) { toast(e.message, 'error') }
  }
  const importFile = async (file) => {
    if (!file) return
    const form = new FormData(); form.append('file', file)
    await run(() => api('/api/license/import', { method: 'POST', form }), 'License activated from file')
  }

  if (!st) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  const licensed = st.licensed
  return (
    <div style={{ maxWidth: 900 }}>
      <PageHead title="License" subtitle="Standalone license — every feature is included when the license is valid" />
      <div className="card card-pad" style={{ marginBottom: 16 }}>
        <div className="row" style={{ gap: 14 }}>
          <div className="kpi-ic" style={{ background: licensed ? 'var(--teal-50)' : '#fdeaea', color: licensed ? '#13776f' : 'var(--red)', width: 52, height: 52, borderRadius: 14, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {licensed ? <BadgeCheck size={28} /> : <ShieldAlert size={28} />}
          </div>
          <div className="grow"><h2>{licensed ? 'Licensed — Standalone license' : 'Not licensed'}</h2><p className="muted">{st.message}{st.server_message && !licensed ? ` · ${st.server_message}` : ''}</p></div>
          {owner && licensed && <div className="row">
            {st.mode === 'online' && <button className="btn ghost" onClick={() => run(() => api('/api/license/check', { method: 'POST' }), 'License checked')} disabled={busy}><RefreshCw size={16} /> Check for renewal</button>}
            <button className="btn ghost" onClick={async () => { if (await confirm({ title: 'Deactivate this device', message: 'Remove the license from this server so it can be used on another one?', danger: true, ok: 'Deactivate' })) run(() => api('/api/license/deactivate', { method: 'POST' }), 'Device deactivated') }}><Power size={16} /> Deactivate this device</button>
          </div>}
        </div>
        {owner && (
          <dl className="kv" style={{ marginTop: 16 }}>
            <dt>Edition</dt><dd>{st.edition ? 'Standalone license' : '—'}</dd>
            <dt>Activation mode</dt><dd style={{ textTransform: 'capitalize' }}>{st.mode || '—'}</dd>
            <dt>License key</dt><dd className="mono">{st.license_key || '—'}</dd>
            <dt>Valid from</dt><dd>{fmtDate(st.valid_from)}</dd>
            <dt>Valid until</dt><dd>{st.valid_until ? fmtDate(st.valid_until) : st.licensed ? 'Lifetime' : '—'}</dd>
            <dt>Days left</dt><dd>{st.days_left ?? (st.licensed ? '∞' : '—')}</dd>
            <dt>Device name</dt><dd>{st.device_name}</dd>
            <dt>Last check</dt><dd>{st.last_check ? fmtDateTime(st.last_check) : '—'}</dd>
          </dl>
        )}
      </div>
      {!owner ? <Alert tone="info">Only the owner can activate or change the license.</Alert> : (
        <div className="card card-pad">
          <h2 className="row" style={{ marginBottom: 12 }}><KeyRound size={18} /> {licensed ? 'Change license / renew' : 'Activate'}</h2>
          {err && <div style={{ marginBottom: 12 }}><Alert tone="error">{err}</Alert></div>}
          <Field label="License key" hint="25 characters: XXXXX-XXXXX-XXXXX-XXXXX-XXXXX">
            <input className="mono" value={key} onChange={(e) => setKey(fmtKey(e.target.value, 25))} placeholder="XXXXX-XXXXX-XXXXX-XXXXX-XXXXX" name="license_key" autoComplete="off" spellCheck={false} />
          </Field>
          <div style={{ marginTop: 16 }}><Tabs tabs={[{ value: 'offline', label: 'Offline', icon: WifiOff }, { value: 'online', label: 'Online', icon: Globe }]} value={tab} onChange={setTab} /></div>
          {tab === 'online' ? (
            <div className="stack">
              <p className="muted">Needs internet access from this server to the licensing server.</p>
              <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn primary" disabled={busy || key.replace(/-/g, '').length !== 25} onClick={() => run(() => api('/api/license/activate-online', { method: 'POST', body: { license_key: key } }), 'License activated')}><Globe size={16} /> Activate online</button></div>
            </div>
          ) : (
            <div className="stack">
              <Alert tone="info">Send this code and your license key to your vendor. You will receive an activation key.</Alert>
              {req && <>
                <div className="codebox" data-testid="request-code">{req.code}</div>
                {req.stale && <Alert tone="warn">This code is {req.age_days} days old (valid {req.request_age_days} days). Press <b>Refresh activation code</b> and send the new code.</Alert>}
                <div className="row">
                  <button className="btn ghost sm" onClick={copy}><Copy size={14} /> Copy</button>
                  <button className="btn ghost sm" onClick={share}><Share2 size={14} /> Share / email</button>
                  <button className="btn ghost sm" onClick={save}><Download size={14} /> Save to file</button>
                  <button className="btn ghost sm" onClick={refresh}><RefreshCw size={14} /> Refresh activation code</button>
                </div>
                <p className="muted small">Use <b>Refresh activation code</b> when the vendor reports “code already used”, when the code is older than {req.request_age_days} days, or when renewing after expiry. Each code can be used only once.</p>
              </>}
              <Field label="Activation key (120 characters from the vendor)">
                <textarea className="mono" rows={4} value={ak} onChange={(e) => setAk(fmtKey(e.target.value, 120))} placeholder="Paste the activation key" name="activation_key" spellCheck={false} />
              </Field>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <label className="btn ghost"><FileUp size={16} /> Import license file<input type="file" accept=".txt,.lic,.license" hidden onChange={(e) => importFile(e.target.files[0])} /></label>
                <button className="btn primary" disabled={busy || key.replace(/-/g, '').length !== 25 || ak.replace(/-/g, '').length !== 120} onClick={() => run(() => api('/api/license/activate-offline', { method: 'POST', body: { license_key: key, activation_key: ak } }), 'License activated')} data-testid="activate-offline">
                  <BadgeCheck size={16} /> Activate</button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
