import { Fragment, useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  Activity, AlertTriangle, Bell, Building2, CheckCircle2, Cpu, Database, Download, HardDrive, History, Info,
  Lock, MemoryStick, Network, Palette, RefreshCw, RotateCcw, Save, Server, Smartphone, Upload, Wrench,
} from 'lucide-react'
import { api, download } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { Alert, Field, Modal, PageHead, Spinner, Tabs, Toggle, useConfirm, useInterval, useToast } from '../lib/ui'

const OWNER_TABS = [
  { value: 'general', label: 'General', icon: Building2 }, { value: 'branding', label: 'Branding', icon: Palette },
  { value: 'app', label: 'App install', icon: Smartphone }, { value: 'security', label: 'Security', icon: Lock },
  { value: 'notifications', label: 'Notifications', icon: Bell }, { value: 'server', label: 'Server', icon: Server },
  { value: 'database', label: 'Database', icon: Database }, { value: 'backup', label: 'Backup', icon: HardDrive },
  { value: 'server-analytics', label: 'Server analytics', icon: Activity }, { value: 'db-analytics', label: 'DB analytics', icon: Cpu },
  { value: 'audit', label: 'Audit log', icon: History }, { value: 'about', label: 'About', icon: Info },
]
const ADMIN_TABS = OWNER_TABS.filter((t) => ['audit', 'about'].includes(t.value))

/* ---------- shared hook for business settings ---------- */
function useAppSettings() {
  const [s, setS] = useState(null)
  const [err, setErr] = useState('')
  const load = useCallback(() => api('/api/settings/app').then(setS).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])
  return { s, setS, err, load }
}

function SaveBar({ onSave, busy }) {
  return <div className="row" style={{ justifyContent: 'flex-end', marginTop: 18 }}><button className="btn primary" onClick={onSave} disabled={busy} data-testid="settings-save"><Save size={16} /> {busy ? 'Saving…' : 'Save changes'}</button></div>
}

function useSaver(setS, keys) {
  const toast = useToast()
  const { loadConfig } = useApp()
  const [busy, setBusy] = useState(false)
  const save = async (s) => {
    setBusy(true)
    const body = {}
    keys.forEach((k) => { if (k in s) body[k] = s[k] })
    try { setS(await api('/api/settings/app', { method: 'PUT', body })); toast('Settings saved'); loadConfig() } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  return { save, busy }
}

function General() {
  const { s, setS, err } = useAppSettings()
  const { save, busy } = useSaver(setS, ['company_name', 'plant_name', 'default_validity_hours', 'overstay_minutes', 'dock_overstay_minutes', 'vehicle_types', 'purposes'])
  if (!s) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  const set = (k) => (e) => setS({ ...s, [k]: e.target.value })
  return (
    <div className="card card-pad">
      <div className="form-grid">
        <Field label="Company name" className="span-2"><input value={s.company_name} onChange={set('company_name')} name="company_name" /></Field>
        <Field label="Plant / site name"><input value={s.plant_name} onChange={set('plant_name')} name="plant_name" /></Field>
        <Field label="Default pass validity (hours)" hint="Used when 'valid till' is not changed"><input type="number" min="1" value={s.default_validity_hours} onChange={set('default_validity_hours')} /></Field>
        <Field label="Overstay alert after (minutes inside)"><input type="number" min="10" value={s.overstay_minutes} onChange={set('overstay_minutes')} /></Field>
        <Field label="Dock over-time alert (minutes at dock)"><input type="number" min="10" value={s.dock_overstay_minutes} onChange={set('dock_overstay_minutes')} /></Field>
        <Field label="Vehicle types (one per line)" className="span-3 "><textarea rows={5} value={s.vehicle_types.join('\n')} onChange={(e) => setS({ ...s, vehicle_types: e.target.value.split('\n') })} /></Field>
        <Field label="Purposes (one per line)" className="span-3"><textarea rows={4} value={s.purposes.join('\n')} onChange={(e) => setS({ ...s, purposes: e.target.value.split('\n') })} /></Field>
      </div>
      <SaveBar onSave={() => save({ ...s, vehicle_types: s.vehicle_types.filter((x) => x.trim()), purposes: s.purposes.filter((x) => x.trim()) })} busy={busy} />
    </div>
  )
}

function Branding() {
  const { config, loadConfig } = useApp()
  const toast = useToast()
  const upload = async (file) => {
    if (!file) return
    const form = new FormData(); form.append('file', file)
    try { await api('/api/settings/logo/client', { method: 'POST', form }); toast('Client logo updated'); loadConfig() } catch (e) { toast(e.message, 'error') }
  }
  const reset = async () => { try { await api('/api/settings/logo/client', { method: 'DELETE' }); toast('Default client logo restored'); loadConfig() } catch (e) { toast(e.message, 'error') } }
  return (
    <div className="card card-pad">
      <p className="muted" style={{ marginBottom: 14 }}>The client logo is shown at the top-left of every page, on the sign-in screen and on the printed gate pass. Upload PNG / JPG / WEBP (max 2 MB); a transparent PNG gives the best result.</p>
      <div className="grid g-3">
        <div className="logo-tile">
          <b className="small">Client logo (top-left)</b>
          <div className="prev"><img src={config?.logos?.client} alt="Client logo" /></div>
          <div className="row">
            <label className="btn sm ghost" data-testid="upload-logo"><Upload size={14} /> Upload<input type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => { upload(e.target.files[0]); e.target.value = '' }} /></label>
            <button className="btn sm ghost" onClick={reset}><RotateCcw size={14} /> Default</button>
          </div>
        </div>
      </div>
    </div>
  )
}

function AppInstall() {
  const { s, setS, err } = useAppSettings()
  const { save, busy } = useSaver(setS, ['pwa_install_enabled'])
  if (!s) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  return (
    <div className="card card-pad">
      <div className="setting-row">
        <div><b>Show “Install the app” on the login screen</b><p>Lets users install the web application (PWA) on desktops, laptops and phones. Default: enabled.</p></div>
        <Toggle checked={s.pwa_install_enabled} onChange={(v) => { setS({ ...s, pwa_install_enabled: v }); save({ pwa_install_enabled: v }) }} disabled={busy} />
      </div>
      <div style={{ marginTop: 14 }}><Alert tone="info">Browsers allow installing only from a secure address. Turn on <b>HTTPS</b> in the Server tab and install the root certificate on each device (download link on that tab). On the same computer, <b>http://localhost</b> also works.</Alert></div>
    </div>
  )
}

function SecurityTab() {
  const { s, setS, err } = useAppSettings()
  const { save, busy } = useSaver(setS, ['session_timeout_minutes', 'password_min_length', 'lockout_attempts', 'lockout_minutes'])
  if (!s) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  const set = (k) => (e) => setS({ ...s, [k]: e.target.value })
  return (
    <div className="card card-pad">
      <div className="form-grid">
        <Field label="Session timeout (minutes)" hint="Users sign in again after this time. 720 = 12-hour shift."><input type="number" min="5" value={s.session_timeout_minutes} onChange={set('session_timeout_minutes')} /></Field>
        <Field label="Minimum password length"><input type="number" min="6" max="64" value={s.password_min_length} onChange={set('password_min_length')} /></Field>
        <div />
        <Field label="Lock account after failed attempts"><input type="number" min="3" value={s.lockout_attempts} onChange={set('lockout_attempts')} /></Field>
        <Field label="Lock duration (minutes)"><input type="number" min="1" value={s.lockout_minutes} onChange={set('lockout_minutes')} /></Field>
      </div>
      <SaveBar onSave={() => save(s)} busy={busy} />
    </div>
  )
}

function Notifications() {
  const { s, setS, err } = useAppSettings()
  const toast = useToast()
  const keys = ['email_enabled', 'smtp_host', 'smtp_port', 'smtp_tls', 'smtp_user', 'smtp_password', 'smtp_from', 'message_template']
  const { save, busy } = useSaver(setS, keys)
  const [test, setTest] = useState({ channel: 'email', to: '' })
  const [log, setLog] = useState(null)
  useEffect(() => { api('/api/settings/notifications/log').then(setLog).catch(() => {}) }, [])
  if (!s) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  const set = (k) => (e) => setS({ ...s, [k]: e.target.value })
  const runTest = async () => {
    try { const r = await api('/api/settings/notifications/test', { method: 'POST', body: test }); toast(r.message, r.ok ? 'ok' : 'error') } catch (e) { toast(e.message, 'error') }
  }
  return (
    <div className="stack">
      <Alert tone="info">The gate pass (QR + code + details) is e-mailed to the driver through your internal mail server. If e-mail is off or the driver has no e-mail address, print the gate pass or show it from the vehicle page. WhatsApp and SMS will be added when the gateway APIs are available.</Alert>
      <div className="card card-pad">
        <div className="row between"><h2>Email (SMTP)</h2><Toggle checked={s.email_enabled} onChange={(v) => setS({ ...s, email_enabled: v })} label="Enabled" /></div>
        <div className="form-grid" style={{ marginTop: 12 }}>
          <Field label="SMTP host"><input value={s.smtp_host} onChange={set('smtp_host')} placeholder="mail.company.local" /></Field>
          <Field label="Port"><input type="number" value={s.smtp_port} onChange={set('smtp_port')} /></Field>
          <Field label="From address"><input value={s.smtp_from} onChange={set('smtp_from')} /></Field>
          <Field label="Username"><input value={s.smtp_user} onChange={set('smtp_user')} autoComplete="off" /></Field>
          <Field label="Password" hint={s.smtp_password_set ? 'Saved — leave empty to keep' : ''}><input type="password" value={s.smtp_password || ''} onChange={set('smtp_password')} autoComplete="new-password" /></Field>
          <div style={{ alignSelf: 'end', paddingBottom: 10 }}><Toggle checked={s.smtp_tls} onChange={(v) => setS({ ...s, smtp_tls: v })} label="Use STARTTLS" /></div>
        </div>
      </div>
      <div className="card card-pad">
        <h2>E-mail message</h2>
        <div className="form-grid" style={{ marginTop: 12 }}>
          <Field label="Message template" className="span-3" hint="Placeholders: {driver_name} {vehicle_no} {code} {valid_until} {company} {plant} {purpose} {transporter} {ref_no}">
            <textarea value={s.message_template} onChange={set('message_template')} />
          </Field>
        </div>
      </div>
      <SaveBar onSave={() => save(s)} busy={busy} />
      <div className="card card-pad">
        <h2>Send a test e-mail</h2>
        <div className="row" style={{ marginTop: 10 }}>
                    <input className="input grow" style={{ minWidth: 200 }} value={test.to} onChange={(e) => setTest({ ...test, to: e.target.value })} placeholder="E-mail address" />
          <button className="btn ghost" onClick={runTest} disabled={test.to.length < 3}>Send test</button>
        </div>
      </div>
      <div className="card">
        <div className="card-head"><h2>Recent delivery log</h2></div>
        {!log ? <Spinner /> : log.length === 0 ? <p className="card-pad muted">No messages yet.</p> : (
          <div className="table-wrap" style={{ maxHeight: 320 }}><table className="tbl responsive"><thead><tr><th>Time</th><th>Channel</th><th>To</th><th>Status</th><th>Detail</th></tr></thead>
            <tbody>{log.slice(0, 60).map((r, i) => <tr key={i}><td data-label="Time">{fmtDateTime(r.at)}</td><td data-label="Channel">{r.channel}</td><td data-label="To">{r.recipient}</td><td data-label="Status"><span className={`badge ${r.status === 'sent' ? 'tone-green' : 'tone-amber'}`}>{r.status}</span></td><td data-label="Detail" className="small muted">{r.detail}</td></tr>)}</tbody></table></div>
        )}
      </div>
    </div>
  )
}

function useRestartWatcher() {
  const toast = useToast()
  const [restarting, setRestarting] = useState(false)
  const start = (newUrl) => {
    setRestarting(true)
    let tries = 0
    const iv = setInterval(async () => {
      tries += 1
      try {
        const r = await fetch(newUrl ? `${newUrl}api/health` : '/api/health', { cache: 'no-store' })
        if (r.ok) { clearInterval(iv); setRestarting(false); toast('Server is back online'); if (newUrl && !newUrl.startsWith(window.location.origin)) window.location.href = newUrl }
      } catch { /* still restarting */ }
      if (tries > 60) { clearInterval(iv); setRestarting(false); if (newUrl) window.location.href = newUrl }
    }, 2000)
  }
  return { restarting, start }
}

const coversHost = (names, host) => {
  const h = (host || '').trim().toLowerCase()
  return names.some((n) => {
    n = n.toLowerCase()
    if (n === h) return true
    if (n.startsWith('*.')) { const i = h.indexOf('.'); return i > 0 && h.slice(i + 1) === n.slice(2) }
    return false
  })
}

function CertDetails({ c, title, domain }) {
  if (!c?.exists) return null
  const domainOk = domain && domain.trim() ? coversHost(c.names, domain) : null
  const tone = c.expired ? 'tone-red' : c.days_left <= 30 ? 'tone-amber' : 'tone-green'
  return (
    <div className="cert-box">
      <div className="row between"><b>{title}</b><span className={`badge ${tone}`}>{c.expired ? 'Expired' : `${c.days_left} days left`}</span></div>
      <dl className="kv" style={{ marginTop: 10 }}>
        <dt>Issued to</dt><dd className="small">{c.subject}</dd>
        <dt>Issued by</dt><dd className="small">{c.issuer}{c.self_signed ? (c.issuer.includes('Gate Dock Tracker') ? ' (built-in)' : ' (self-signed)') : ''}</dd>
        <dt>Covers</dt><dd className="small">{c.names.join(', ') || '—'}</dd>
        <dt>Valid</dt><dd>{fmtDateTime(c.valid_from)} → {fmtDateTime(c.valid_until)}</dd>
        {domainOk !== null && <><dt>Domain</dt><dd>{domainOk
          ? <span className="badge tone-green">Matches the domain</span> : <span className="badge tone-red">Does not cover the domain</span>}</dd></>}
        <dt>SHA-256</dt><dd className="mono small" style={{ wordBreak: 'break-all' }}>{c.sha256}</dd>
      </dl>
    </div>
  )
}

function ServerTab() {
  const toast = useToast()
  const confirm = useConfirm()
  const [s, setS] = useState(null)
  const [f, setF] = useState(null)
  const [extra, setExtra] = useState('')
  const [err, setErr] = useState('')
  const [files, setFiles] = useState({ certificate: null, private_key: null, password: '' })
  const [upErr, setUpErr] = useState('')
  const [busy, setBusy] = useState(false)
  const { restarting, start } = useRestartWatcher()
  // refresh server data only; keeps unsaved changes in the form
  const load = useCallback(() => api('/api/settings/server').then(setS).catch((e) => setErr(e.message)), [])
  useEffect(() => {
    api('/api/settings/server').then((x) => {
      setS(x); setF({ port: x.port, https: x.https, domain: x.domain, ssl_mode: x.ssl_mode, http_redirect_port: x.http_redirect_port || '',
        proxy_mode: x.proxy_mode, trusted_proxies: x.trusted_proxies, host: x.host })
    }).catch((e) => setErr(e.message))
  }, [])
  if (!s || !f) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  const names = extra.split(/[\s,]+/).filter(Boolean)
  const isPfx = files.certificate && /\.(pfx|p12)$/i.test(files.certificate.name)
  const body = () => ({ port: Number(f.port), https: f.https, domain: (f.domain || '').trim(), ssl_mode: f.ssl_mode,
    http_redirect_port: f.https && !f.proxy_mode ? Number(f.http_redirect_port || 0) : 0, extra_names: names,
    proxy_mode: f.proxy_mode, trusted_proxies: f.trusted_proxies || '127.0.0.1', host: f.host || '0.0.0.0' })
  const scheme = f.https ? 'https' : 'http'
  const internal = `http://${!f.host || f.host === '0.0.0.0' ? '127.0.0.1' : f.host}:${f.port}/`
  const preview = f.proxy_mode ? `https://${(f.domain || '').trim() || 'your-domain'}/` : `${scheme}://${(f.domain || '').trim() || s.ips.find((i) => i !== '127.0.0.1') || 'server'}${(f.https && Number(f.port) === 443) || (!f.https && Number(f.port) === 80) ? '' : ':' + f.port}/`

  const apply = async () => {
    if (!await confirm({ title: 'Apply server settings', message: `The server will restart and be available at ${preview}. Connected users reconnect automatically.`, ok: 'Apply & restart' })) return
    try {
      const r = await api('/api/settings/server', { method: 'PUT', body: body() })
      if (r.warning) toast(r.warning, 'error', 7000)
      await api('/api/system/restart', { method: 'POST' })
      if (f.proxy_mode) { toast(`Restarting… then open ${r.new_url} (through IIS)`, 'info', 9000); start() } else { toast('Restarting server…', 'info'); start(r.new_url) }
    } catch (e) { toast(e.message, 'error') }
  }
  const upload = async () => {
    setUpErr('')
    const form = new FormData()
    form.append('certificate', files.certificate)
    if (files.private_key && !isPfx) form.append('private_key', files.private_key)
    form.append('password', files.password)
    setBusy(true)
    try {
      await api('/api/settings/server/certificate', { method: 'POST', form })
      toast('Certificate uploaded and checked'); setFiles({ certificate: null, private_key: null, password: '' }); load()
    } catch (e) { setUpErr(e.message) } finally { setBusy(false) }
  }
  const removeCert = async () => {
    if (!await confirm({ title: 'Remove uploaded certificate', message: 'Remove the uploaded certificate and use the built-in certificate?', danger: true, ok: 'Remove' })) return
    try { const r = await api('/api/settings/server/certificate', { method: 'DELETE' }); toast(r.restart_required ? 'Removed — apply & restart to use the built-in certificate' : 'Removed'); load() } catch (e) { toast(e.message, 'error') }
  }
  const regen = async () => { try { await api('/api/settings/server/regenerate-cert', { method: 'POST', body: body() }); toast('Certificate regenerated — restart to use it'); load() } catch (e) { toast(e.message, 'error') } }
  const restart = async () => {
    if (!await confirm({ title: 'Restart server', message: 'Restart the application service now?', ok: 'Restart' })) return
    try { await api('/api/system/restart', { method: 'POST' }); toast('Restarting…', 'info'); start() } catch (e) { toast(e.message, 'error') }
  }
  return (
    <div className="stack">
      {restarting && <Alert tone="warn">Server is restarting… this page reconnects automatically.</Alert>}
      {s.active_cert?.exists && (s.active_cert.expired || s.active_cert.days_left <= 30) && <Alert tone="warn">The SSL certificate in use {s.active_cert.expired ? 'has expired' : `expires in ${s.active_cert.days_left} day(s)`}. Upload a renewed certificate below.</Alert>}

      <div className="card card-pad">
        <h2 className="row"><Network size={18} /> Address &amp; domain</h2>
        <div className="form-grid" style={{ marginTop: 12 }}>
          <Field label={f.proxy_mode ? 'Domain name (published by IIS)' : 'Domain name (optional)'} className="span-2" hint="Host name users type, e.g. gate.hlmando.local. Your IT team must point this name (DNS A-record) to this server's IP address.">
            <input value={f.domain} onChange={(e) => setF({ ...f, domain: e.target.value })} placeholder="gate.hlmando.local" name="domain" autoComplete="off" spellCheck={false} />
          </Field>
          <Field label={f.proxy_mode ? 'Internal port' : 'Port'} hint={f.proxy_mode ? 'Free port used only between IIS and this app, e.g. 8090' : '1–65535 · 443 for HTTPS without a port in the address'}>
            <input type="number" min="1" max="65535" value={f.port} onChange={(e) => setF({ ...f, port: e.target.value })} name="port" />
          </Field>
        </div>
        <div className="addr-preview"><span className="muted small">Application address after saving{f.proxy_mode ? ' (through IIS)' : ''}</span><b className="mono">{preview}</b>
          {f.proxy_mode && <span className="muted small">Internal address used by IIS: <span className="mono">{internal}</span></span>}</div>
      </div>

      <div className="card card-pad">
        <h2 className="row"><Server size={18} /> Publishing</h2>
        <div className="row" style={{ marginTop: 12 }}>
          {[[false, 'This application serves the address directly'], [true, 'Published through IIS (reverse proxy, shared port 443)']].map(([v, l]) => (
            <label key={String(v)} className={`check ${f.proxy_mode === v ? 'on' : ''}`}><input type="radio" name="publishing" checked={f.proxy_mode === v} onChange={() => setF({ ...f, proxy_mode: v, host: v ? '127.0.0.1' : '0.0.0.0' })} /> {l}</label>
          ))}
        </div>
        {f.proxy_mode && <div className="stack" style={{ marginTop: 14 }}>
          <Alert tone="info">IIS owns port 443 and the SSL certificate and forwards <b>{(f.domain || '').trim() || 'your domain'}</b> to this application on <b className="mono">{internal}</b>. The application then runs without HTTPS on its internal port. Download the ready <b>web.config</b> for the IIS site (see the manual, “Running behind IIS”).</Alert>
          <div className="form-grid">
            <Field label="Listen on" hint="Recommended: 'This computer only' when IIS runs on this same server, so users can reach the app only through IIS.">
              <select value={f.host} onChange={(e) => setF({ ...f, host: e.target.value })} name="host">
                <option value="127.0.0.1">This computer only (127.0.0.1)</option>
                <option value="0.0.0.0">All addresses (IIS on another server)</option>
                {s.ips.filter((i) => i !== '127.0.0.1').map((i) => <option key={i} value={i}>{i}</option>)}
              </select>
            </Field>
            <Field label="Trusted proxy IP addresses" className="span-2" hint={`IIS server address(es), comma separated. Their X-Forwarded-For header gives the real user IP for the audit log. Your connection now comes from ${s.client_ip}.`}>
              <input value={f.trusted_proxies} onChange={(e) => setF({ ...f, trusted_proxies: e.target.value })} name="trusted_proxies" placeholder="127.0.0.1" />
            </Field>
          </div>
          <div className="row">
            <button className="btn subtle" onClick={() => download('/api/settings/server/iis-web-config', 'web.config')} data-testid="iis-config"><Download size={16} /> Download IIS web.config</button>
            <span className="muted small">Apply first if you changed the port or listen address, then download.</span>
          </div>
          <div className="row" style={{ justifyContent: 'flex-end' }}>
            <button className="btn ghost" onClick={restart}><RefreshCw size={16} /> Restart service</button>
            <button className="btn primary" onClick={apply} data-testid="apply-proxy"><Save size={16} /> Apply &amp; restart</button>
          </div>
        </div>}
      </div>

      {!f.proxy_mode && <div className="card card-pad">
        <div className="row between"><h2 className="row"><Lock size={18} /> HTTPS / SSL</h2>
          <Toggle checked={f.https} onChange={(v) => setF({ ...f, https: v })} label="Use HTTPS" /></div>
        <p className="muted small" style={{ marginTop: 6 }}>HTTPS encrypts all traffic and is needed to install the app (PWA) on other devices.</p>
        {f.https && <>
          <div className="row" style={{ marginTop: 14 }}>
            {[['builtin', 'Built-in certificate (automatic)'], ['custom', 'My SSL certificate (company / CA issued)']].map(([v, l]) => (
              <label key={v} className={`check ${f.ssl_mode === v ? 'on' : ''}`}><input type="radio" name="ssl_mode" checked={f.ssl_mode === v} onChange={() => setF({ ...f, ssl_mode: v })} /> {l}</label>
            ))}
          </div>
          {f.ssl_mode === 'builtin' ? (
            <div style={{ marginTop: 14 }}>
              <Alert tone="info">A certificate is created on this server for its name, IP addresses and the domain above. Install the <b>root certificate</b> once on each PC / phone so browsers trust it.</Alert>
              <div className="form-grid" style={{ marginTop: 12 }}>
                <Field label="Extra host names / IPs (optional)" className="span-3" hint={`Detected automatically: ${[...s.host_names, ...s.ips].join(', ')}`}>
                  <input value={extra} onChange={(e) => setExtra(e.target.value)} placeholder="gate2.hlmando.local, 10.0.0.25" />
                </Field>
              </div>
              <div className="row" style={{ marginTop: 10 }}>
                <button className="btn ghost sm" onClick={() => download('/api/public/ca.crt', 'GateDockTracker-RootCA.crt')} disabled={!s.cert.exists}><Download size={14} /> Root certificate</button>
                <button className="btn ghost sm" onClick={regen}><RefreshCw size={14} /> Regenerate</button>
              </div>
              <div style={{ marginTop: 12 }}><CertDetails c={s.cert} title="Built-in certificate" domain={s.domain} /></div>
            </div>
          ) : (
            <div style={{ marginTop: 14 }} className="stack">
              <Alert tone="info">Upload the certificate for your domain from your IT team or certificate authority: a <b>.pfx / .p12</b> file with its password, or a <b>.crt / .pem</b> file with its <b>.key</b> file. Browsers trust it without installing anything on devices when it is issued by a trusted / company CA.</Alert>
              {upErr && <Alert tone="error">{upErr}</Alert>}
              <div className="form-grid">
                <Field label="Certificate file" hint=".pfx, .p12, .crt, .cer or .pem (include the chain if provided)">
                  <input type="file" accept=".pfx,.p12,.crt,.cer,.pem" onChange={(e) => setFiles({ ...files, certificate: e.target.files[0] || null })} name="certificate" />
                </Field>
                {!isPfx && <Field label="Private key file" hint=".key or .pem">
                  <input type="file" accept=".key,.pem" onChange={(e) => setFiles({ ...files, private_key: e.target.files[0] || null })} name="private_key" />
                </Field>}
                <Field label={isPfx ? 'PFX password' : 'Key password (if any)'}>
                  <input type="password" value={files.password} onChange={(e) => setFiles({ ...files, password: e.target.value })} autoComplete="new-password" name="cert_password" />
                </Field>
              </div>
              <div className="row">
                <button className="btn subtle" onClick={upload} disabled={busy || !files.certificate || (!isPfx && !files.private_key && !files.certificate?.name.match(/\.pem$/i))} data-testid="upload-cert"><Upload size={16} /> {busy ? 'Checking…' : 'Upload & check'}</button>
                {s.custom_cert.exists && <button className="btn ghost" onClick={removeCert}>Remove uploaded certificate</button>}
              </div>
              {s.custom_cert.exists ? <CertDetails c={s.custom_cert} title="Uploaded certificate" domain={f.domain} /> : <p className="muted small">No certificate uploaded yet.</p>}
            </div>
          )}
          <div className="form-grid" style={{ marginTop: 16 }}>
            <Field label="Redirect HTTP to HTTPS (optional)" hint="Port for plain http:// links, usually 80. Requests are forwarded to the HTTPS address. Leave empty to disable.">
              <input type="number" min="0" max="65535" value={f.http_redirect_port} onChange={(e) => setF({ ...f, http_redirect_port: e.target.value })} placeholder="80" name="http_redirect_port" />
            </Field>
          </div>
        </>}
        <div className="row" style={{ marginTop: 18, justifyContent: 'flex-end' }}>
          <button className="btn ghost" onClick={restart}><RefreshCw size={16} /> Restart service</button>
          <button className="btn primary" onClick={apply} data-testid="apply-server"><Save size={16} /> Apply &amp; restart</button>
        </div>
      </div>}

      {s.https && s.active_cert?.exists && <div className="card card-pad"><CertDetails c={s.active_cert} domain={s.domain} title={`Certificate in use now (${s.active_cert.mode === 'custom' ? 'uploaded' : 'built-in'})`} /></div>}

      <div className="card card-pad">
        <h2>Access addresses</h2>
        <p className="muted small" style={{ margin: '6px 0 10px' }}>Use one of these in browsers and in the mobile app (server URL). Open the firewall for any new port.</p>
        <div className="row">
          {s.domain && <span className="chip mono">{s.url}</span>}
          {s.ips.filter((i) => i !== '127.0.0.1').concat(s.host_names).map((h) => <span key={h} className="chip mono">{s.https ? 'https' : 'http'}://{h}:{s.port}</span>)}
        </div>
      </div>
    </div>
  )
}

function DatabaseTab() {
  const toast = useToast()
  const [cur, setCur] = useState(null)
  const [f, setF] = useState(null)
  const [msg, setMsg] = useState(null)
  const [confirmPw, setConfirmPw] = useState('')
  const [ask, setAsk] = useState(false)
  const [busy, setBusy] = useState(false)
  const { restarting, start } = useRestartWatcher()
  useEffect(() => {
    api('/api/settings/database').then((d) => {
      setCur(d)
      setF({ type: d.type, sqlite_path: d.sqlite_path, server: d.mssql.server || '', port: d.mssql.port || 1433, database: d.mssql.database || 'GateDock', username: d.mssql.username || '', password: '', copy_data: true })
    }).catch((e) => toast(e.message, 'error'))
  }, [toast])
  if (!f) return <Spinner />
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const test = async () => {
    setBusy(true); setMsg(null)
    try { setMsg(await api('/api/settings/database/test', { method: 'POST', body: { ...f, port: Number(f.port) } })) } catch (e) { setMsg({ ok: false, message: e.message }) } finally { setBusy(false) }
  }
  const apply = async () => {
    setBusy(true)
    try {
      const r = await api('/api/settings/database/apply', { method: 'POST', body: { ...f, port: Number(f.port), confirm_password: confirmPw } })
      setAsk(false); setConfirmPw(''); toast(r.message, 'info'); start()
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  return (
    <div className="stack">
      {restarting && <Alert tone="warn">Server is restarting with the new database…</Alert>}
      <Alert tone="info">Currently using <b>{cur.active_type === 'mssql' ? 'Microsoft SQL Server' : 'SQLite (built-in)'}</b>. SQLite needs no extra software. SQL Server is recommended for many users or when your IT team manages backups.</Alert>
      <div className="card card-pad">
        <div className="row">
          {[['sqlite', 'SQLite (built-in, no setup)'], ['mssql', 'Microsoft SQL Server']].map(([v, l]) => (
            <label key={v} className={`check ${f.type === v ? 'on' : ''}`}><input type="radio" name="dbtype" checked={f.type === v} onChange={() => setF({ ...f, type: v })} /> <Database size={16} /> {l}</label>
          ))}
        </div>
        <div className="form-grid" style={{ marginTop: 16 }}>
          {f.type === 'sqlite' ? (
            <Field label="Database file" className="span-3" hint="Leave as is to use the default file in the data folder."><input value={f.sqlite_path} onChange={set('sqlite_path')} /></Field>
          ) : <>
            <Field label="Server / instance" required hint="e.g. SQLSERVER01 or 10.0.0.5"><input value={f.server} onChange={set('server')} name="server" /></Field>
            <Field label="Port"><input type="number" value={f.port} onChange={set('port')} /></Field>
            <Field label="Database name" required hint="Must exist; tables are created automatically"><input value={f.database} onChange={set('database')} /></Field>
            <Field label="SQL login" required><input value={f.username} onChange={set('username')} autoComplete="off" name="db_username" /></Field>
            <Field label="Password" hint={cur.mssql.password_set ? 'Saved — leave empty to keep' : ''}><input type="password" value={f.password} onChange={set('password')} autoComplete="new-password" name="db_password" /></Field>
          </>}
          <div className="span-3"><label className="check"><input type="checkbox" checked={f.copy_data} onChange={(e) => setF({ ...f, copy_data: e.target.checked })} /> Copy all existing data to the selected database (recommended)</label>
            <p className="muted small" style={{ marginTop: 6 }}>If not copied, users, docks, transporters and settings are still copied so you can sign in.</p></div>
        </div>
        {msg && <div style={{ marginTop: 14 }}><Alert tone={msg.ok ? 'ok' : 'error'}>{msg.message}</Alert></div>}
        <div className="row" style={{ marginTop: 16, justifyContent: 'flex-end' }}>
          <button className="btn ghost" onClick={test} disabled={busy} data-testid="db-test"><Network size={16} /> Test connection</button>
          <button className="btn primary" onClick={() => setAsk(true)} disabled={busy}><Save size={16} /> Save &amp; switch</button>
        </div>
      </div>
      {ask && (
        <Modal title="Confirm database change" onClose={() => setAsk(false)} footer={<>
          <button className="btn ghost" onClick={() => setAsk(false)}>Cancel</button>
          <button className="btn primary" onClick={apply} disabled={busy || !confirmPw}>{busy ? 'Working…' : 'Switch & restart'}</button>
        </>}>
          <p className="muted" style={{ marginBottom: 12 }}>The server restarts using the selected database. A backup of SQLite data is kept in the backups folder.</p>
          <Field label="Your owner password" required><input type="password" value={confirmPw} onChange={(e) => setConfirmPw(e.target.value)} autoComplete="current-password" /></Field>
        </Modal>
      )}
    </div>
  )
}

function BackupTab() {
  const toast = useToast()
  const { s, setS } = useAppSettings()
  const { save } = useSaver(setS, ['backup_enabled', 'backup_keep'])
  const [b, setB] = useState(null)
  const [file, setFile] = useState(null)
  const [pw, setPw] = useState('')
  const { restarting, start } = useRestartWatcher()
  const load = useCallback(() => api('/api/settings/backups').then(setB).catch((e) => toast(e.message, 'error')), [toast])
  useEffect(() => { load() }, [load])
  if (!b || !s) return <Spinner />
  const create = async () => { try { await api('/api/settings/backups', { method: 'POST' }); toast('Backup created'); load() } catch (e) { toast(e.message, 'error') } }
  const restore = async () => {
    const form = new FormData(); form.append('file', file); form.append('confirm_password', pw)
    try { const r = await api('/api/settings/backups/restore', { method: 'POST', form }); toast(r.message, 'info'); setFile(null); start() } catch (e) { toast(e.message, 'error') }
  }
  if (b.db_type !== 'sqlite') return <Alert tone="info">The database is Microsoft SQL Server. Use SQL Server Agent / your IT backup policy for backups.</Alert>
  return (
    <div className="stack">
      {restarting && <Alert tone="warn">Restoring and restarting…</Alert>}
      <div className="card card-pad">
        <div className="setting-row"><div><b>Automatic daily backup</b><p>Runs once a day after 1 AM and keeps the newest copies.</p></div>
          <Toggle checked={s.backup_enabled} onChange={(v) => { setS({ ...s, backup_enabled: v }); save({ backup_enabled: v }) }} /></div>
        <div className="setting-row"><div><b>Copies to keep</b></div>
          <div className="row"><input className="input" type="number" min="1" style={{ width: 90 }} value={s.backup_keep} onChange={(e) => setS({ ...s, backup_keep: e.target.value })} /><button className="btn sm ghost" onClick={() => save({ backup_keep: s.backup_keep })}>Save</button></div></div>
      </div>
      <div className="card">
        <div className="card-head"><h2>Backups</h2><button className="btn primary sm" onClick={create} data-testid="backup-now"><HardDrive size={14} /> Back up now</button></div>
        {b.items.length === 0 ? <p className="card-pad muted">No backups yet.</p> : (
          <div className="table-wrap"><table className="tbl responsive"><thead><tr><th>File</th><th>Created</th><th className="num">Size</th><th /></tr></thead>
            <tbody>{b.items.map((x) => <tr key={x.name}><td data-label="File" className="mono small">{x.name}</td><td data-label="Created">{fmtDateTime(x.created)}</td><td data-label="Size" className="num">{x.size_mb} MB</td>
              <td data-label=""><button className="btn sm ghost" onClick={() => download(`/api/settings/backups/${encodeURIComponent(x.name)}`, x.name)}><Download size={14} /> Download</button></td></tr>)}</tbody></table></div>
        )}
      </div>
      <div className="card card-pad">
        <h2>Restore from a backup file</h2>
        <p className="muted small" style={{ margin: '6px 0 12px' }}>Replaces all current data. A safety copy of the current database is saved first.</p>
        <div className="row">
          <input type="file" accept=".db" onChange={(e) => setFile(e.target.files[0])} />
          <input className="input" type="password" style={{ maxWidth: 240 }} placeholder="Owner password" value={pw} onChange={(e) => setPw(e.target.value)} />
          <button className="btn danger" disabled={!file || !pw} onClick={restore}><Upload size={16} /> Restore</button>
        </div>
      </div>
    </div>
  )
}

function Meter({ value, label, sub }) {
  const tone = value > 90 ? 'bad' : value > 75 ? 'warn' : ''
  return <div><div className="stat-line"><span>{label}</span><b>{value?.toFixed ? value.toFixed(1) : value}%</b></div><div className={`meter ${tone}`}><i style={{ width: `${Math.min(100, value || 0)}%` }} /></div>{sub && <div className="muted small" style={{ marginTop: 4 }}>{sub}</div>}</div>
}

function Spark({ series, field }) {
  const vals = series.map((p) => p[field] || 0)
  const max = Math.max(1, ...vals)
  const pts = vals.map((v, i) => `${(i / Math.max(1, vals.length - 1)) * 300},${88 - (v / max) * 80}`).join(' ')
  return (
    <svg className="spark" viewBox="0 0 300 90" preserveAspectRatio="none" role="img" aria-label={field}>
      <defs><linearGradient id={`g-${field}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#2aa8a0" stopOpacity=".35" /><stop offset="1" stopColor="#2aa8a0" stopOpacity="0" /></linearGradient></defs>
      <polyline points={`0,90 ${pts} 300,90`} fill={`url(#g-${field})`} stroke="none" />
      <polyline points={pts} fill="none" stroke="#2b2e83" strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

const uptime = (s) => { const d = Math.floor(s / 86400); const h = Math.floor((s % 86400) / 3600); const m = Math.floor((s % 3600) / 60); return `${d ? d + 'd ' : ''}${h}h ${m}m` }

function ServerAnalytics() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const load = useCallback(() => api('/api/system/server').then((x) => { setD(x); setErr('') }).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])
  useInterval(load, 5000)
  if (!d) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  return (
    <div className="stack">
      {d.warnings.length ? d.warnings.map((w) => <Alert key={w} tone="warn">{w}</Alert>) : <Alert tone="ok" icon={false}><span className="row"><CheckCircle2 size={18} /> No bottlenecks detected. Live update every 5 seconds.</span></Alert>}
      <div className="grid g-4">
        <div className="card card-pad"><Meter value={d.cpu.percent} label="CPU" sub={`${d.cpu.cores} cores / ${d.cpu.threads} threads${d.cpu.load ? ` · load ${d.cpu.load.join(' ')}` : ''}`} /></div>
        <div className="card card-pad"><Meter value={d.memory.percent} label="Memory" sub={`${d.memory.used_gb} of ${d.memory.total_gb} GB · swap ${d.memory.swap_percent}%`} /></div>
        <div className="card card-pad"><div className="stat-line"><span>API requests / min</span><b>{d.requests.rpm}</b></div><div className="muted small">avg {d.requests.avg_ms} ms · p95 {d.requests.p95_ms} ms · errors {d.requests.errors}</div></div>
        <div className="card card-pad"><div className="stat-line"><span>App process</span><b>{d.process.memory_mb} MB</b></div><div className="muted small">CPU {d.process.cpu_percent}% · {d.process.threads} threads · up {uptime(d.app_uptime_s)}</div></div>
      </div>
      <div className="grid g-2">
        <div className="card"><div className="card-head"><h2><Activity size={17} /> Requests per minute (30 min)</h2></div><div className="card-pad"><Spark series={d.requests.series} field="count" /></div></div>
        <div className="card"><div className="card-head"><h2><Activity size={17} /> Avg response time ms (30 min)</h2></div><div className="card-pad"><Spark series={d.requests.series} field="avg_ms" /></div></div>
      </div>
      <div className="grid g-2">
        <div className="card"><div className="card-head"><h2><HardDrive size={17} /> Disks</h2></div><div className="card-pad stack">{d.disks.map((x) => <Meter key={x.mount} value={x.percent} label={`${x.mount} (${x.fs})`} sub={`${x.used_gb} of ${x.total_gb} GB`} />)}</div></div>
        <div className="card"><div className="card-head"><h2><Cpu size={17} /> Per-core CPU</h2></div>
          <div className="card-pad" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(110px,1fr))', gap: 10 }}>{d.cpu.per_core.map((v, i) => <Meter key={i} value={v} label={`Core ${i + 1}`} />)}</div></div>
      </div>
      <div className="card"><div className="card-head"><h2>Slowest API endpoints</h2></div>
        <div className="table-wrap"><table className="tbl responsive"><thead><tr><th>Endpoint</th><th className="num">Calls</th><th className="num">Avg ms</th><th className="num">Max ms</th><th className="num">Errors</th></tr></thead>
          <tbody>{d.requests.slowest_routes.map((r) => <tr key={r.route}><td data-label="Endpoint" className="mono small">{r.route}</td><td data-label="Calls" className="num">{r.count}</td><td data-label="Avg ms" className="num">{r.avg_ms}</td><td data-label="Max ms" className="num">{r.max_ms}</td><td data-label="Errors" className="num">{r.errors}</td></tr>)}</tbody></table></div></div>
      <div className="card card-pad">
        <h2 style={{ marginBottom: 10 }}><Server size={17} /> Server details</h2>
        <dl className="kv">
          <dt>Host</dt><dd>{d.host} ({d.ips.join(', ')})</dd><dt>Operating system</dt><dd>{d.os}</dd><dt>CPU</dt><dd>{d.cpu.model}</dd>
          <dt>Server started</dt><dd>{fmtDateTime(d.boot_time)}</dd><dt>App version</dt><dd>{d.app_version} · Python {d.python}</dd>
          <dt>Listening</dt><dd>{d.https ? 'HTTPS' : 'HTTP'} port {d.port}</dd><dt>Network I/O</dt><dd>sent {d.network.sent_mb} MB · received {d.network.recv_mb} MB</dd>
          <dt>Disk I/O</dt><dd>read {d.disk_io.read_mb ?? '—'} MB · written {d.disk_io.write_mb ?? '—'} MB</dd>
          <dt>Data folder</dt><dd className="mono small">{d.data_dir}</dd><dt>Connections</dt><dd>{d.process.connections} open · {d.process.open_files} files</dd>
        </dl>
      </div>
    </div>
  )
}

function DbAnalytics() {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => api('/api/system/database').then((x) => { setD(x); setErr('') }).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])
  useInterval(load, 10000)
  if (!d) return err ? <Alert tone="error">{err}</Alert> : <Spinner />
  const opt = async () => { setBusy(true); try { const r = await api('/api/system/database/optimise', { method: 'POST' }); toast(r.message); load() } catch (e) { toast(e.message, 'error') } finally { setBusy(false) } }
  const q = d.queries
  const det = d.details || {}
  return (
    <div className="stack">
      {d.warnings.length ? d.warnings.map((w) => <Alert key={w} tone="warn">{w}</Alert>) : <Alert tone="ok" icon={false}><span className="row"><CheckCircle2 size={18} /> Database is healthy. Live update every 10 seconds.</span></Alert>}
      <div className="grid g-4">
        <div className="card card-pad"><div className="stat-line"><span>Engine</span><b>{d.type === 'mssql' ? 'SQL Server' : 'SQLite'}</b></div><div className="muted small">ping {d.ping_ms} ms</div></div>
        <div className="card card-pad"><div className="stat-line"><span>Size</span><b>{det.size_mb ?? '—'} MB</b></div><div className="muted small">{d.type === 'sqlite' ? `WAL ${det.wal_size_mb} MB · free pages ${det.fragmentation_percent}%` : `${det.connections ?? '—'} sessions`}</div></div>
        <div className="card card-pad"><div className="stat-line"><span>Queries / sec</span><b>{q.qps}</b></div><div className="muted small">{q.queries} in last 5 min</div></div>
        <div className="card card-pad"><div className="stat-line"><span>Query time</span><b>{q.avg_ms} ms</b></div><div className="muted small">p95 {q.p95_ms} ms · slow ≥ {q.slow_threshold_ms} ms</div></div>
      </div>
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn ghost" onClick={opt} disabled={busy} data-testid="db-optimise"><Wrench size={16} /> {busy ? 'Optimising…' : 'Optimise database'}</button></div>
      <div className="card"><div className="card-head"><h2>Most expensive queries (since start)</h2></div>
        <div className="table-wrap"><table className="tbl responsive"><thead><tr><th>Query</th><th className="num">Calls</th><th className="num">Avg ms</th><th className="num">Max ms</th><th className="num">Total ms</th></tr></thead>
          <tbody>{q.top_queries.map((r, i) => <tr key={i}><td data-label="Query" className="mono small" style={{ maxWidth: 520, wordBreak: 'break-all' }}>{r.sql}</td><td data-label="Calls" className="num">{r.count}</td><td data-label="Avg ms" className="num">{r.avg_ms}</td><td data-label="Max ms" className="num">{r.max_ms}</td><td data-label="Total ms" className="num">{r.total_ms}</td></tr>)}</tbody></table></div></div>
      <div className="card"><div className="card-head"><h2>Slow queries</h2></div>
        {q.slow_queries.length === 0 ? <p className="card-pad muted">No slow queries recorded.</p> : <div className="table-wrap"><table className="tbl responsive"><thead><tr><th>Time</th><th className="num">ms</th><th>Query</th></tr></thead>
          <tbody>{q.slow_queries.map((r, i) => <tr key={i}><td data-label="Time">{new Date(r.at * 1000).toLocaleTimeString()}</td><td data-label="ms" className="num">{r.ms}</td><td data-label="Query" className="mono small">{r.sql}</td></tr>)}</tbody></table></div>}</div>
      <div className="grid g-2">
        <div className="card"><div className="card-head"><h2>Tables</h2></div>
          <div className="table-wrap"><table className="tbl responsive"><thead><tr><th>Table</th><th className="num">Rows</th><th className="num">Indexes</th></tr></thead>
            <tbody>{d.tables.map((t) => <tr key={t.name}><td data-label="Table" className="mono small">{t.name}</td><td data-label="Rows" className="num">{t.rows.toLocaleString()}</td><td data-label="Indexes" className="num">{t.indexes}</td></tr>)}</tbody></table></div></div>
        <div className="card card-pad"><h2 style={{ marginBottom: 10 }}>Details</h2>
          <dl className="kv">{Object.entries(det).filter(([, v]) => typeof v !== 'object' || v === null).map(([k, v]) => <Fragment key={k}><dt>{k.replace(/_/g, ' ')}</dt><dd className="small" style={{ wordBreak: 'break-all' }}>{String(v ?? '—')}</dd></Fragment>)}<dt>Pool</dt><dd className="small">{d.pool || '—'}</dd></dl>
          {det.note && <div style={{ marginTop: 10 }}><Alert tone="info">{det.note}</Alert></div>}
        </div>
      </div>
      {d.type === 'mssql' && ['top_waits', 'expensive_queries', 'fragmented_indexes', 'missing_indexes'].map((key) => (det[key]?.length ? (
        <div className="card" key={key}><div className="card-head"><h2>{key.replace(/_/g, ' ')}</h2></div>
          <div className="table-wrap"><table className="tbl responsive"><thead><tr>{Object.keys(det[key][0]).map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{det[key].map((r, i) => <tr key={i}>{Object.entries(r).map(([c, v]) => <td key={c} data-label={c} className="small">{String(v ?? '')}</td>)}</tr>)}</tbody></table></div></div>
      ) : null))}
    </div>
  )
}

function Audit() {
  const [rows, setRows] = useState(null)
  const [q, setQ] = useState('')
  const load = useCallback(() => api(`/api/system/audit?q=${encodeURIComponent(q)}`).then(setRows).catch(() => setRows([])), [q])
  useEffect(() => { load() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="card">
      <div className="card-head"><form className="row grow" onSubmit={(e) => { e.preventDefault(); load() }}><input className="input" style={{ maxWidth: 320 }} placeholder="Search action, user or target" value={q} onChange={(e) => setQ(e.target.value)} /><button className="btn ghost">Search</button></form></div>
      {!rows ? <Spinner /> : <div className="table-wrap" style={{ maxHeight: '65vh' }}><table className="tbl responsive"><thead><tr><th>Time</th><th>User</th><th>Action</th><th>Target</th><th>Detail</th><th>IP</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}><td data-label="Time">{fmtDateTime(r.at)}</td><td data-label="User">{r.user || '—'}</td><td data-label="Action"><span className="chip">{r.action}</span></td><td data-label="Target">{r.target}</td><td data-label="Detail" className="small muted">{r.detail}</td><td data-label="IP" className="mono small">{r.ip}</td></tr>)}</tbody></table></div>}
    </div>
  )
}

function About() {
  const { config } = useApp()
  const [a, setA] = useState(null)
  useEffect(() => { api('/api/system/about').then(setA).catch(() => {}) }, [])
  return (
    <div className="card card-pad">
      <div className="row" style={{ gap: 18, marginBottom: 16 }}><img src={config?.logos?.isens} alt="iSENS" style={{ height: 44 }} /><div><h2>Gate &amp; Dock Tracker</h2><p className="muted">Version {config?.version}</p></div></div>
      <dl className="kv">
        <dt>Customer</dt><dd>{config?.company_name}</dd><dt>Database</dt><dd>{a?.db === 'mssql' ? 'Microsoft SQL Server' : 'SQLite'}</dd>
        <dt>Data folder</dt><dd className="mono small">{a?.data_dir}</dd><dt>Updates</dt><dd>Run the newer setup file on the server. Data and settings are kept.</dd>
        <dt>Copyright</dt><dd>© {new Date().getFullYear()} GB TECH CORP. All rights reserved.</dd>
      </dl>
    </div>
  )
}

const PANES = { general: General, branding: Branding, app: AppInstall, security: SecurityTab, notifications: Notifications, server: ServerTab,
  database: DatabaseTab, backup: BackupTab, 'server-analytics': ServerAnalytics, 'db-analytics': DbAnalytics, audit: Audit, about: About }

export default function Settings() {
  const { user } = useApp()
  const { tab } = useParams()
  const nav = useNavigate()
  const tabs = user.role === 'owner' ? OWNER_TABS : ADMIN_TABS
  const cur = tabs.find((t) => t.value === tab) ? tab : tabs[0].value
  const Pane = PANES[cur]
  return (
    <>
      <PageHead title="Settings" subtitle={user.role === 'owner' ? 'Configure the application, server, database and monitor performance' : 'Audit log and system information'} />
      <Tabs tabs={tabs} value={cur} onChange={(v) => nav(`/settings/${v}`)} />
      {user.role !== 'owner' && <div style={{ marginBottom: 14 }}><Alert tone="info"><AlertTriangle size={14} /> Only the owner can change system settings.</Alert></div>}
      <Pane />
    </>
  )
}
