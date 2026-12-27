import { useCallback, useEffect, useState } from 'react'
import { Building2, Pencil, Plus } from 'lucide-react'
import { api } from '../lib/api'
import { Alert, Empty, Field, Modal, PageHead, Spinner, Toggle, useToast } from '../lib/ui'

const EMPTY = { name: '', contact_person: '', phone: '', email: '', active: true }

export default function Transporters() {
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')
  const load = useCallback(() => api('/api/masters/transporters').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])
  const save = async () => {
    setErr('')
    try {
      await api(edit.id ? `/api/masters/transporters/${edit.id}` : '/api/masters/transporters', { method: edit.id ? 'PUT' : 'POST', body: edit })
      toast('Transporter saved'); setEdit(null); load()
    } catch (e) { setErr(e.message) }
  }
  return (
    <>
      <PageHead title="Transporters" subtitle="Transport companies — used for auto-complete and performance reports"
        actions={<button className="btn primary" onClick={() => { setErr(''); setEdit({ ...EMPTY }) }} data-testid="add-transporter"><Plus size={16} /> Add transporter</button>} />
      <div className="card">
        {!rows ? <Spinner /> : rows.length === 0 ? <Empty icon={Building2} title="No transporters yet" /> : (
          <div className="table-wrap"><table className="tbl responsive">
            <thead><tr><th>Name</th><th>Contact</th><th>Phone</th><th>Email</th><th>Status</th><th /></tr></thead>
            <tbody>{rows.map((t) => (
              <tr key={t.id}>
                <td data-label="Name"><b>{t.name}</b></td><td data-label="Contact">{t.contact_person || '—'}</td><td data-label="Phone">{t.phone || '—'}</td><td data-label="Email">{t.email || '—'}</td>
                <td data-label="Status">{t.active ? <span className="badge tone-green">Active</span> : <span className="badge tone-grey">Inactive</span>}</td>
                <td data-label=""><button className="btn sm ghost" onClick={() => { setErr(''); setEdit({ ...t }) }}><Pencil size={14} /> Edit</button></td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </div>
      {edit && (
        <Modal title={edit.id ? 'Edit transporter' : 'Add transporter'} onClose={() => setEdit(null)} footer={<>
          <button className="btn ghost" onClick={() => setEdit(null)}>Cancel</button>
          <button className="btn primary" onClick={save} disabled={!edit.name.trim()} data-testid="save-transporter">Save</button>
        </>}>
          <div className="stack">
            {err && <Alert tone="error">{err}</Alert>}
            <Field label="Company name" required><input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} name="name" /></Field>
            <Field label="Contact person"><input value={edit.contact_person} onChange={(e) => setEdit({ ...edit, contact_person: e.target.value })} /></Field>
            <div className="grid g-2">
              <Field label="Phone"><input value={edit.phone} onChange={(e) => setEdit({ ...edit, phone: e.target.value })} /></Field>
              <Field label="Email"><input value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} /></Field>
            </div>
            <Toggle checked={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} label="Active" />
          </div>
        </Modal>
      )}
    </>
  )
}
