import { useEffect, useState } from 'react'
import { FileSpreadsheet, FileText, Play, Printer } from 'lucide-react'
import { api, download, qs } from '../lib/api'
import { daysAgoISO, todayISO, tzOffset } from '../lib/format'
import { Alert, Empty, Field, PageHead, Spinner, useToast } from '../lib/ui'

export default function Reports() {
  const toast = useToast()
  const [kinds, setKinds] = useState([])
  const [kind, setKind] = useState('turnaround')
  const [f, setF] = useState({ date_from: daysAgoISO(6), date_to: todayISO(), transporter: '', dock_id: '', status: '', vehicle_no: '' })
  const [lk, setLk] = useState({ transporters: [] })
  const [docks, setDocks] = useState([])
  const [rep, setRep] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api('/api/reports').then(setKinds).catch((e) => setErr(e.message))
    api('/api/masters/lookups').then(setLk).catch(() => {})
    api('/api/masters/docks').then(setDocks).catch(() => {})
  }, [])

  const params = () => qs({ ...f, tz: tzOffset() })
  const run = async () => {
    setBusy(true); setErr('')
    try { setRep(await api(`/api/reports/${kind}${params()}`)) } catch (e) { setErr(e.message); setRep(null) } finally { setBusy(false) }
  }
  useEffect(() => { run() }, [kind]) // eslint-disable-line react-hooks/exhaustive-deps

  const exp = async (fmt) => {
    try { await download(`/api/reports/${kind}/export${params()}&fmt=${fmt}`, `${kind}.${fmt}`); toast('Report downloaded') } catch (e) { toast(e.message, 'error') }
  }
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))
  const preset = (days) => setF((x) => ({ ...x, date_from: daysAgoISO(days), date_to: todayISO() }))

  return (
    <>
      <PageHead title="Reports" subtitle="Turnaround, dock utilisation, transporter performance and registers"
        actions={<>
          <button className="btn ghost" onClick={() => exp('csv')} disabled={!rep}><FileText size={16} /> CSV</button>
          <button className="btn ghost" onClick={() => exp('xlsx')} disabled={!rep} data-testid="export-xlsx"><FileSpreadsheet size={16} /> Excel</button>
          <button className="btn ghost hide-sm" onClick={() => window.print()} disabled={!rep}><Printer size={16} /> Print</button>
        </>} />
      <div className="card card-pad no-print" style={{ marginBottom: 16 }}>
        <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          <Field label="Report">
            <select value={kind} onChange={(e) => setKind(e.target.value)} data-testid="report-kind">
              {kinds.map((k) => <option key={k.kind} value={k.kind}>{k.title}</option>)}
            </select>
          </Field>
          <Field label="From"><input type="date" value={f.date_from} onChange={set('date_from')} /></Field>
          <Field label="To"><input type="date" value={f.date_to} onChange={set('date_to')} /></Field>
          <Field label="Transporter">
            <select value={f.transporter} onChange={set('transporter')}><option value="">All</option>{lk.transporters.map((t) => <option key={t}>{t}</option>)}</select>
          </Field>
          <Field label="Dock">
            <select value={f.dock_id} onChange={set('dock_id')}><option value="">All</option>{docks.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}</select>
          </Field>
          <Field label="Vehicle no."><input value={f.vehicle_no} onChange={set('vehicle_no')} placeholder="Any" /></Field>
        </div>
        <div className="row" style={{ marginTop: 14 }}>
          <span className="muted small">Quick range:</span>
          <button className="btn sm ghost" onClick={() => preset(0)}>Today</button>
          <button className="btn sm ghost" onClick={() => preset(6)}>7 days</button>
          <button className="btn sm ghost" onClick={() => preset(29)}>30 days</button>
          <div className="grow" />
          <button className="btn primary" onClick={run} disabled={busy} data-testid="run-report"><Play size={16} /> Run report</button>
        </div>
      </div>
      {err && <Alert tone="error">{err}</Alert>}
      <div className="card">
        <div className="card-head"><h2>{rep?.title || 'Report'}</h2>{rep && <span className="muted small">{rep.rows.length} row(s) · {f.date_from} to {f.date_to}</span>}</div>
        {busy ? <Spinner /> : !rep ? null : rep.rows.length === 0 ? <Empty title="No data for this period" text="Change the dates or filters and run again." /> : (
          <div className="table-wrap" style={{ maxHeight: '65vh' }}>
            <table className="tbl responsive">
              <thead><tr>{rep.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{rep.rows.map((r, i) => (
                <tr key={i}>{r.map((v, j) => <td key={j} data-label={rep.columns[j]} className={typeof v === 'number' ? 'num' : ''}>{v === null || v === '' ? '—' : String(v)}</td>)}</tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </div>
    </>
  )
}
