import { useCallback, useEffect, useState } from 'react'
import { Pencil, Plus, Warehouse } from 'lucide-react'
import { api } from '../lib/api'
import { fmtMin, since } from '../lib/format'
import { Alert, Empty, Field, Modal, PageHead, Spinner, Toggle, useToast } from '../lib/ui'

export default function Docks() {
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')
  const load = useCallback(() => api('/api/masters/docks').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])

  const save = async () => {
    setErr('')
    try {
      await api(edit.id ? `/api/masters/docks/${edit.id}` : '/api/masters/docks', { method: edit.id ? 'PUT' : 'POST', body: edit })
      toast(edit.id ? 'Dock updated' : 'Dock added'); setEdit(null); load()
    } catch (e) { setErr(e.message) }
  }
  return (
    <>
      <PageHead title="Docks" subtitle="Dock stations where loading and unloading happens"
        actions={<button className="btn primary" onClick={() => { setErr(''); setEdit({ code: '', name: '', location: '', active: true }) }} data-testid="add-dock"><Plus size={16} /> Add dock</button>} />
      <div className="card">
        {!rows ? <Spinner /> : rows.length === 0 ? <Empty icon={Warehouse} title="No docks yet" text="Add docks such as D1, D2… so dock staff can select them." /> : (
          <div className="table-wrap"><table className="tbl responsive">
            <thead><tr><th>Code</th><th>Name</th><th>Location</th><th>Now</th><th>Status</th><th /></tr></thead>
            <tbody>{rows.map((d) => (
              <tr key={d.id}>
                <td data-label="Code"><b>{d.code}</b></td><td data-label="Name">{d.name}</td><td data-label="Location">{d.location || '—'}</td>
                <td data-label="Now">{d.occupied_by ? <span className="badge tone-violet">{d.occupied_by.vehicle_no} · {fmtMin(since(d.occupied_by.since))}</span> : <span className="badge tone-teal">Free</span>}</td>
                <td data-label="Status">{d.active ? <span className="badge tone-green">Active</span> : <span className="badge tone-grey">Inactive</span>}</td>
                <td data-label=""><button className="btn sm ghost" onClick={() => { setErr(''); setEdit({ ...d }) }}><Pencil size={14} /> Edit</button></td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </div>
      {edit && (
        <Modal title={edit.id ? `Edit dock ${edit.code}` : 'Add dock'} onClose={() => setEdit(null)} footer={<>
          <button className="btn ghost" onClick={() => setEdit(null)}>Cancel</button>
          <button className="btn primary" onClick={save} disabled={!edit.code.trim() || !edit.name.trim()} data-testid="save-dock">Save</button>
        </>}>
          <div className="stack">
            {err && <Alert tone="error">{err}</Alert>}
            <Field label="Dock code" required hint="Short code shown everywhere, e.g. D1"><input value={edit.code} onChange={(e) => setEdit({ ...edit, code: e.target.value })} name="code" /></Field>
            <Field label="Name" required><input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} name="name" placeholder="Dock 1 - Inbound" /></Field>
            <Field label="Location"><input value={edit.location} onChange={(e) => setEdit({ ...edit, location: e.target.value })} placeholder="Warehouse A" /></Field>
            <Toggle checked={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} label="Active (available for docking)" />
          </div>
        </Modal>
      )}
    </>
  )
}
