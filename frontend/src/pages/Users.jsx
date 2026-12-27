import { useCallback, useEffect, useState } from 'react'
import { KeyRound, Pencil, Plus, Unlock, Users as UsersIcon } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime, ROLE_LABEL } from '../lib/format'
import { Alert, Empty, Field, Modal, PageHead, Spinner, Toggle, useConfirm, useToast } from '../lib/ui'

const ROLE_HELP = {
  owner: 'Everything, including settings, license, database and server.',
  admin: 'Registrations, masters, users (except owner/admin), reports, scanning.',
  operator: 'Register vehicles, manage passes, dashboard and reports.',
  security: 'Mobile / scan console: log gate entry only.',
  dock: 'Mobile / scan console: dock start, dock end and gate exit.',
  viewer: 'Read-only dashboard, vehicles and reports.',
}
const EMPTY = { username: '', full_name: '', email: '', mobile: '', role: 'operator', password: '', active: true, default_dock_id: null }

export default function Users() {
  const { user } = useApp()
  const toast = useToast()
  const confirm = useConfirm()
  const [rows, setRows] = useState(null)
  const [docks, setDocks] = useState([])
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')
  const [temp, setTemp] = useState(null)
  const load = useCallback(() => api('/api/users').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load(); api('/api/masters/docks').then(setDocks).catch(() => {}) }, [load])

  const roles = Object.keys(ROLE_LABEL).filter((r) => user.role === 'owner' || !['owner', 'admin'].includes(r))
  const save = async () => {
    setErr('')
    try {
      const body = { ...edit, default_dock_id: edit.default_dock_id ? Number(edit.default_dock_id) : null }
      await api(edit.id ? `/api/users/${edit.id}` : '/api/users', { method: edit.id ? 'PUT' : 'POST', body })
      toast(edit.id ? 'User updated' : 'User created — they must change the password at first sign-in'); setEdit(null); load()
    } catch (e) { setErr(e.message) }
  }
  const reset = async (u) => {
    if (!await confirm({ title: 'Reset password', message: `Create a temporary password for ${u.full_name}? They will be signed out everywhere.`, ok: 'Reset' })) return
    try { const r = await api(`/api/users/${u.id}/reset-password`, { method: 'POST' }); setTemp({ user: u, pw: r.temporary_password }); load() } catch (e) { toast(e.message, 'error') }
  }
  const unlock = async (u) => { try { await api(`/api/users/${u.id}/unlock`, { method: 'POST' }); toast('Account unlocked'); load() } catch (e) { toast(e.message, 'error') } }
  const canEdit = (u) => user.role === 'owner' || !['owner', 'admin'].includes(u.role)

  return (
    <>
      <PageHead title="Users & Roles" subtitle="Staff accounts for the web application and the mobile app"
        actions={<button className="btn primary" onClick={() => { setErr(''); setEdit({ ...EMPTY }) }} data-testid="add-user"><Plus size={16} /> Add user</button>} />
      <div className="grid g-3" style={{ marginBottom: 16 }}>
        {Object.entries(ROLE_HELP).filter(([r]) => roles.includes(r)).map(([r, h]) => (
          <div key={r} className="card card-pad" style={{ padding: 14 }}><b>{ROLE_LABEL[r]}</b><p className="muted small">{h}</p></div>
        ))}
      </div>
      <div className="card">
        {!rows ? <Spinner /> : rows.length === 0 ? <Empty icon={UsersIcon} title="No users" /> : (
          <div className="table-wrap"><table className="tbl responsive">
            <thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Mobile</th><th>Last sign-in</th><th>Status</th><th /></tr></thead>
            <tbody>{rows.map((u) => (
              <tr key={u.id}>
                <td data-label="Name"><b>{u.full_name}</b><div className="muted small">{u.email}</div></td>
                <td data-label="Username" className="mono">{u.username}</td>
                <td data-label="Role"><span className="chip">{ROLE_LABEL[u.role]}</span></td>
                <td data-label="Mobile">{u.mobile || '—'}</td>
                <td data-label="Last sign-in">{fmtDateTime(u.last_login_at)}</td>
                <td data-label="Status">{!u.active ? <span className="badge tone-grey">Disabled</span> : u.locked ? <span className="badge tone-red">Locked</span> : <span className="badge tone-green">Active</span>}</td>
                <td data-label="">{canEdit(u) && <div className="row" style={{ gap: 6, justifyContent: 'flex-end' }}>
                  {u.locked && <button className="btn sm ghost" onClick={() => unlock(u)}><Unlock size={14} /> Unlock</button>}
                  <button className="btn sm ghost" onClick={() => reset(u)}><KeyRound size={14} /> Reset</button>
                  <button className="btn sm ghost" onClick={() => { setErr(''); setEdit({ ...u, password: '' }) }}><Pencil size={14} /> Edit</button>
                </div>}</td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </div>
      {edit && (
        <Modal title={edit.id ? `Edit ${edit.full_name}` : 'Add user'} onClose={() => setEdit(null)} footer={<>
          <button className="btn ghost" onClick={() => setEdit(null)}>Cancel</button>
          <button className="btn primary" onClick={save} data-testid="save-user">Save</button>
        </>}>
          <div className="stack">
            {err && <Alert tone="error">{err}</Alert>}
            <div className="grid g-2">
              <Field label="Full name" required><input value={edit.full_name} onChange={(e) => setEdit({ ...edit, full_name: e.target.value })} name="full_name" /></Field>
              <Field label="Username" required hint="Used to sign in"><input value={edit.username} disabled={!!edit.id} onChange={(e) => setEdit({ ...edit, username: e.target.value.trim() })} name="username" autoComplete="off" /></Field>
              <Field label="Role" required>
                <select value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })} name="role">{roles.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}</select>
              </Field>
              {edit.role === 'dock' ? (
                <Field label="Default dock" hint="Pre-selected in the dock app">
                  <select value={edit.default_dock_id || ''} onChange={(e) => setEdit({ ...edit, default_dock_id: e.target.value })}><option value="">None</option>{docks.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}</select>
                </Field>
              ) : <div />}
              <Field label="Mobile"><input value={edit.mobile} onChange={(e) => setEdit({ ...edit, mobile: e.target.value })} /></Field>
              <Field label="Email"><input value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} /></Field>
            </div>
            <p className="muted small">{ROLE_HELP[edit.role]}</p>
            <Field label={edit.id ? 'New password (leave empty to keep)' : 'Initial password'} required={!edit.id} hint="At least 8 characters with letters and numbers. The user changes it at first sign-in.">
              <input type="password" value={edit.password} onChange={(e) => setEdit({ ...edit, password: e.target.value })} autoComplete="new-password" name="password" />
            </Field>
            <Toggle checked={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} label="Account active" />
          </div>
        </Modal>
      )}
      {temp && (
        <Modal title="Temporary password" onClose={() => setTemp(null)} footer={<button className="btn primary" onClick={() => setTemp(null)}>Done</button>}>
          <p className="muted">Give this password to <b>{temp.user.full_name}</b>. They must change it at the next sign-in.</p>
          <div className="codebox" style={{ marginTop: 12 }}>{temp.pw}</div>
        </Modal>
      )}
    </>
  )
}
