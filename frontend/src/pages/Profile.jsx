import { useState } from 'react'
import { KeyRound, LogOut, ShieldCheck } from 'lucide-react'
import { api, auth } from '../lib/api'
import { useApp } from '../lib/app'
import { ROLE_LABEL } from '../lib/format'
import { Alert, Field, PageHead, useToast } from '../lib/ui'

export default function Profile() {
  const { user, login, logout } = useApp()
  const toast = useToast()
  const [f, setF] = useState({ current_password: '', new_password: '', confirm: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    if (f.new_password !== f.confirm) { setErr('The new passwords do not match.'); return }
    setBusy(true)
    try {
      const r = await api('/api/auth/change-password', { method: 'POST', body: { current_password: f.current_password, new_password: f.new_password } })
      login(r.token, r.user); setF({ current_password: '', new_password: '', confirm: '' }); toast('Password changed')
    } catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }
  const signOutAll = async () => { try { await api('/api/auth/logout-all', { method: 'POST' }) } catch { /* ignore */ } auth.clear(); logout() }
  return (
    <div style={{ maxWidth: 720 }}>
      <PageHead title="My profile" subtitle={`${user.full_name} · @${user.username} · ${ROLE_LABEL[user.role]}`} />
      {user.must_change_password && <div style={{ marginBottom: 16 }}><Alert tone="warn">For security, please set a new password before continuing.</Alert></div>}
      <form className="card card-pad stack" onSubmit={submit}>
        <h2 className="row"><KeyRound size={18} /> Change password</h2>
        {err && <Alert tone="error">{err}</Alert>}
        <Field label="Current password" required><input type="password" autoComplete="current-password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} name="current_password" /></Field>
        <div className="grid g-2">
          <Field label="New password" required hint="At least 8 characters with letters and numbers"><input type="password" autoComplete="new-password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} name="new_password" /></Field>
          <Field label="Confirm new password" required><input type="password" autoComplete="new-password" value={f.confirm} onChange={(e) => setF({ ...f, confirm: e.target.value })} name="confirm" /></Field>
        </div>
        <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn primary" disabled={busy} data-testid="change-pw">Update password</button></div>
      </form>
      <div className="card card-pad" style={{ marginTop: 16 }}>
        <div className="setting-row"><div><b className="row"><ShieldCheck size={17} /> Sign out on all devices</b><p>Ends every session of your account, including mobile devices.</p></div>
          <button className="btn ghost" onClick={signOutAll}><LogOut size={16} /> Sign out everywhere</button></div>
      </div>
    </div>
  )
}
