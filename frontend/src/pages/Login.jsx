import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { DoorOpen, Download, Eye, EyeOff, Lock, LogIn, ScanLine, Smartphone, Timer, Truck, User } from 'lucide-react'
import { api } from '../lib/api'
import { homeFor, useApp } from '../lib/app'
import { Alert } from '../lib/ui'

function useInstall() {
  const [prompt, setPrompt] = useState(window.__installPrompt)
  const [installed, setInstalled] = useState(() => window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone)
  useEffect(() => {
    const h = () => { setPrompt(window.__installPrompt); if (!window.__installPrompt && !prompt) setInstalled(window.matchMedia?.('(display-mode: standalone)').matches) }
    window.addEventListener('gdt-install-available', h)
    return () => window.removeEventListener('gdt-install-available', h)
  }, [prompt])
  return { prompt, installed, setPrompt }
}

function InstallCard() {
  const { prompt, installed, setPrompt } = useInstall()
  const [help, setHelp] = useState(false)
  if (installed) return null
  const secure = window.isSecureContext
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent)
  const install = async () => {
    if (prompt) {
      prompt.prompt()
      const choice = await prompt.userChoice.catch(() => null)
      if (choice?.outcome === 'accepted') { window.__installPrompt = null; setPrompt(null) }
    } else setHelp((h) => !h)
  }
  return (
    <div>
      <div className="install-card">
        <div className="ic"><Smartphone size={22} /></div>
        <div className="grow"><b style={{ fontSize: 14 }}>Install the app</b><div className="muted small">Add Gate &amp; Dock Tracker to your desktop or phone home screen.</div></div>
        <button type="button" className="btn subtle sm" onClick={install} data-testid="install-btn"><Download size={16} /> Install</button>
      </div>
      {help && (
        <div style={{ marginTop: 8 }}>
          <Alert tone="info">
            {!secure ? <>App install needs a secure (HTTPS) address. Ask the owner to enable HTTPS in <b>Settings ▸ Server</b>, then open this page with <b>https://</b>. You can still use the browser menu: <b>⋮ ▸ Add to Home screen</b>.</>
              : ios ? <>On iPhone / iPad: tap <b>Share</b> then <b>Add to Home Screen</b>.</>
                : <>Use the browser menu: <b>⋮ ▸ Install app</b> (Chrome / Edge) or <b>Add to Home screen</b> (Android).</>}
          </Alert>
        </div>
      )}
    </div>
  )
}

export default function Login() {
  const { config, login } = useApp()
  const nav = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (!username.trim() || !password) { setError('Enter your username and password.'); return }
    setBusy(true)
    try {
      const r = await api('/api/auth/login', { method: 'POST', body: { username: username.trim(), password } })
      login(r.token, r.user)
      nav(r.user.must_change_password ? '/profile' : homeFor(r.user.role), { replace: true })
    } catch (err) {
      setError(err.message)
    } finally { setBusy(false) }
  }

  return (
    <div className="login">
      <section className="login-art">
        <svg className="net" viewBox="0 0 600 600" preserveAspectRatio="none" aria-hidden="true">
          <g stroke="rgba(255,255,255,.25)" fill="rgba(255,255,255,.45)">
            <path d="M30 90 L140 300 L50 470 M140 300 L280 380 L380 220 L520 260 L580 120 M380 220 L330 90 L470 40 M520 260 L560 450 L430 560" fill="none" />
            {[[30, 90], [140, 300], [50, 470], [280, 380], [380, 220], [520, 260], [580, 120], [330, 90], [470, 40], [560, 450], [430, 560]].map(([x, y]) => <circle key={x + '' + y} cx={x} cy={y} r="4" />)}
          </g>
        </svg>
        <img src={config?.logos?.['isens-white'] || '/api/public/logo/isens-white'} alt="iSENS" style={{ height: 44, alignSelf: 'flex-start' }} />
        <h1>Third-Party Vehicle Gate Entry &amp; Dock Time Tracking</h1>
        <p>Register vehicles, issue QR gate passes and track every minute from gate entry to dock to gate exit.</p>
        <div className="login-steps">
          <span><Truck size={15} /> Register</span><span><ScanLine size={15} /> Gate entry</span>
          <span><Timer size={15} /> Dock time</span><span><DoorOpen size={15} /> Gate exit</span>
        </div>
      </section>
      <section className="login-form">
        <div className="login-logos">
          <img src={config?.logos?.client || '/api/public/logo/client'} alt={config?.company_name || 'Client'} />
          <img src={config?.logos?.isens || '/api/public/logo/isens'} alt="iSENS" />
        </div>
        <div>
          <h2>Sign in</h2>
          <p className="muted">{config?.company_name} · {config?.plant_name}</p>
        </div>
        <form onSubmit={submit} className="stack" noValidate>
          {error && <Alert tone="error">{error}</Alert>}
          <label className="field">
            <span className="field-label">Username</span>
            <div className="input-icon"><User size={18} /><input autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Enter username" name="username" /></div>
          </label>
          <label className="field">
            <span className="field-label">Password</span>
            <div className="input-icon" style={{ position: 'relative' }}>
              <Lock size={18} />
              <input type={show ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter password" name="password" />
              <button type="button" className="icon-btn sm" style={{ position: 'absolute', right: 8, top: 7 }} onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'}>
                {show ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
          </label>
          <button className="btn primary lg block" disabled={busy} type="submit" data-testid="login-submit"><LogIn size={18} /> {busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
        {config?.pwa_install_enabled && <InstallCard />}
        <p className="copyright">Gate &amp; Dock Tracker v{config?.version} · © {new Date().getFullYear()} GB TECH CORP. All rights reserved.</p>
      </section>
    </div>
  )
}
