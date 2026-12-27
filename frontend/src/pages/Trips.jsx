import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, MapPin, Plus, RefreshCw, Search, Truck } from 'lucide-react'
import { api, qs } from '../lib/api'
import { can, useApp } from '../lib/app'
import { fmtDateTime, fmtMin } from '../lib/format'
import { Empty, PageHead, Spinner, StatusBadge } from '../lib/ui'

const FILTERS = [
  ['', 'All'], ['active', 'Open'], ['registered', 'Registered'], ['on_site', 'On site'], ['docking', 'At dock'],
  ['exited', 'Exited'], ['cancelled', 'Cancelled'], ['expired', 'Expired'],
]

export default function Trips() {
  const { user } = useApp()
  const nav = useNavigate()
  const [sp, setSp] = useSearchParams()
  const [q, setQ] = useState(sp.get('q') || '')
  const status = sp.get('status') || ''
  const page = Number(sp.get('page') || 1)
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')

  const load = useCallback(async () => {
    try { setData(await api(`/api/trips${qs({ q: sp.get('q') || '', status, page, size: 25 })}`)); setErr('') } catch (e) { setErr(e.message) }
  }, [sp, status, page])
  useEffect(() => { load() }, [load])

  const update = (patch) => {
    const n = new URLSearchParams(sp)
    Object.entries(patch).forEach(([k, v]) => (v ? n.set(k, v) : n.delete(k)))
    if (!('page' in patch)) n.delete('page')
    setSp(n)
  }
  const pages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1

  return (
    <>
      <PageHead title="Vehicles & Gate Passes" subtitle="Search, filter and open any registration"
        actions={<>
          <button className="btn ghost" onClick={load}><RefreshCw size={16} /> Refresh</button>
          {can.register(user.role) && <Link className="btn primary" to="/register"><Plus size={16} /> Register Vehicle</Link>}
        </>} />
      <div className="card">
        <div className="card-head">
          <form className="input-icon grow" style={{ maxWidth: 420 }} onSubmit={(e) => { e.preventDefault(); update({ q }) }}>
            <Search size={18} />
            <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Vehicle no., driver, mobile, ref, code or PO" aria-label="Search" />
          </form>
          <div className="row" style={{ gap: 6 }}>
            {FILTERS.map(([v, l]) => (
              <button key={v} className={`btn sm ${status === v ? 'subtle' : 'ghost'}`} onClick={() => update({ status: v })}>{l}</button>
            ))}
          </div>
        </div>
        {err && <div className="card-pad"><div className="alert alert-error">{err}</div></div>}
        {!data ? <Spinner /> : data.items.length === 0 ? (
          <Empty icon={Truck} title="No vehicles found" text="Try another search or filter." />
        ) : (
          <div className="table-wrap">
            <table className="tbl responsive">
              <thead><tr><th>Ref / Code</th><th>Vehicle</th><th>Driver</th><th>Transporter</th><th>Status</th><th>Registered</th><th>Gate in</th><th className="num">Dock time</th><th className="num">Total</th><th>GPS</th></tr></thead>
              <tbody>
                {data.items.map((t) => (
                  <tr key={t.id} className="link" onClick={() => nav(`/trips/${t.id}`)}>
                    <td data-label="Ref / Code"><b className="small">{t.ref_no}</b><div className="mono muted small">#{t.code}</div></td>
                    <td data-label="Vehicle"><span className="veh">{t.vehicle_no}</span><div className="muted small">{t.vehicle_type}</div></td>
                    <td data-label="Driver">{t.driver_name}<div className="muted small">{t.driver_mobile}</div></td>
                    <td data-label="Transporter">{t.transporter || '—'}</td>
                    <td data-label="Status"><StatusBadge status={t.status} /></td>
                    <td data-label="Registered">{fmtDateTime(t.created_at)}</td>
                    <td data-label="Gate in">{fmtDateTime(t.gate_in_at)}</td>
                    <td data-label="Dock time" className="num">{fmtMin(t.dock_min)}</td>
                    <td data-label="Total" className="num">{fmtMin(t.total_min)}</td>
                    <td data-label="GPS" onClick={(e) => e.stopPropagation()}>
                      {t.gps_url ? <a href={t.gps_url} target="_blank" rel="noopener noreferrer" className="btn sm ghost" title="Open GPS tracking"><MapPin size={14} /> Track</a> : <span className="muted">—</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && data.total > data.size && (
          <div className="card-head" style={{ borderTop: '1px solid var(--line)', borderBottom: 0 }}>
            <span className="muted small">{data.total} records · page {page} of {pages}</span>
            <div className="row">
              <button className="btn sm ghost" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}><ChevronLeft size={16} /> Prev</button>
              <button className="btn sm ghost" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}>Next <ChevronRight size={16} /></button>
            </div>
          </div>
        )}
      </div>
    </>
  )
}
