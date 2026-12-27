import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  AlertTriangle, CalendarClock, Clock, DoorOpen, Gauge, LogIn, Plus, RefreshCw, Timer, Truck, Warehouse,
} from 'lucide-react'
import { api } from '../lib/api'
import { can, useApp } from '../lib/app'
import { fmtMin, fmtTime, tzOffset } from '../lib/format'
import { Empty, Kpi, PageHead, Spinner, StatusBadge, useInterval } from '../lib/ui'

function Bars({ data, labels, color }) {
  const max = Math.max(1, ...data)
  return (
    <div className="bars" role="img" aria-label="Chart">
      {data.map((v, i) => (
        <div className="b" key={i} title={`${labels[i]}: ${v}`}>
          {v > 0 && <em>{v}</em>}
          <i style={{ height: `${(v / max) * 100}%`, background: color }} />
          <span>{labels[i]}</span>
        </div>
      ))}
    </div>
  )
}

export default function Dashboard() {
  const { user } = useApp()
  const nav = useNavigate()
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [now, setNow] = useState(Date.now())

  const load = useCallback(async () => {
    try { setD(await api(`/api/dashboard?tz=${tzOffset()}`)); setErr('') } catch (e) { setErr(e.message) }
  }, [])
  useEffect(() => { load() }, [load])
  useInterval(load, 15000)
  useInterval(() => setNow(Date.now()), 30000)

  if (!d) return err ? <div className="alert alert-error">{err}</div> : <Spinner label="Loading dashboard…" />
  const k = d.kpis
  const hours = d.hourly.map((_, i) => (i % 3 === 0 ? `${i}` : ''))
  const firstHour = d.hourly.findIndex((x) => x > 0)
  return (
    <>
      <PageHead title="Live Dashboard" subtitle={<span>Today at a glance · auto-refresh every 15 s · {new Date(now).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</span>}
        actions={<>
          <button className="btn ghost" onClick={load} data-testid="dash-refresh"><RefreshCw size={16} /> Refresh</button>
          {can.register(user.role) && <Link className="btn primary" to="/register"><Plus size={16} /> Register Vehicle</Link>}
        </>} />
      <div className="kpis">
        <Kpi icon={Truck} label="Registered today" value={k.registered_today} sub={`${k.expected} pass(es) open`} onClick={() => nav('/trips?status=registered')} />
        <Kpi icon={LogIn} label="Gate entries" value={k.gate_entries} tone="teal" sub={`${k.exited} exited`} />
        <Kpi icon={Clock} label="Inside · waiting" value={k.waiting} tone="amber" sub={`${k.on_site} on site`} onClick={() => nav('/trips?status=on_site')} />
        <Kpi icon={Warehouse} label="At dock now" value={k.at_dock} tone="violet" sub={`${k.ready_to_exit} ready to exit`} />
        <Kpi icon={Timer} label="Avg. waiting" value={fmtMin(k.avg_waiting)} tone="indigo" />
        <Kpi icon={Gauge} label="Avg. dock time" value={fmtMin(k.avg_dock)} tone="teal" />
        <Kpi icon={DoorOpen} label="Avg. turnaround" value={fmtMin(k.avg_turnaround)} tone="green" />
        <Kpi icon={AlertTriangle} label="Overstay" value={k.overstay} tone={k.overstay ? 'red' : 'green'} sub={`> ${fmtMin(d.overstay_minutes)} inside`} />
      </div>

      <div className="grid g-main">
        <div className="stack">
          <div className="card">
            <div className="card-head"><h2><Warehouse size={18} /> Dock occupancy</h2>
              <div className="legend-row" style={{ padding: 0 }}><span><i style={{ background: '#cdece7' }} />Free</span><span><i style={{ background: '#d3d7f3' }} />Occupied</span><span><i style={{ background: '#f3caca' }} />Over time</span></div>
            </div>
            {d.docks.length === 0 ? (
              <Empty icon={Warehouse} title="No docks yet" text="Add your dock stations so staff can record docking."
                action={can.manage(user.role) && <Link className="btn subtle sm" to="/docks">Add docks</Link>} />
            ) : (
              <div className="docks-grid">
                {d.docks.map((dk) => (
                  <div key={dk.id} className={`dock ${dk.state}`} onClick={() => dk.trip && nav(`/trips/${dk.trip.id}`)} style={{ cursor: dk.trip ? 'pointer' : 'default' }}>
                    <b>{dk.code}</b>
                    {dk.trip ? <><span className="veh">{dk.trip.vehicle_no}</span><small>{dk.trip.transporter || '—'}</small><span className="t">{fmtMin(dk.trip.minutes)}</span></>
                      : <small>Free · {dk.name}</small>}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-head"><h2><Truck size={18} /> Vehicles on site ({d.inside.length})</h2><Link to="/trips?status=on_site" className="small">View all</Link></div>
            {d.inside.length === 0 ? <Empty icon={Truck} title="No vehicles inside" text="Vehicles appear here after security logs the gate entry." /> : (
              <div className="table-wrap">
                <table className="tbl responsive">
                  <thead><tr><th>Vehicle</th><th>Transporter</th><th>Status</th><th>Dock</th><th>Gate in</th><th className="num">Inside for</th></tr></thead>
                  <tbody>
                    {d.inside.map((t) => (
                      <tr key={t.id} className="link" onClick={() => nav(`/trips/${t.id}`)}>
                        <td data-label="Vehicle"><span className="veh">{t.vehicle_no}</span></td>
                        <td data-label="Transporter">{t.transporter || '—'}</td>
                        <td data-label="Status"><StatusBadge status={t.status} /></td>
                        <td data-label="Dock">{t.dock?.code || '—'}</td>
                        <td data-label="Gate in">{fmtTime(t.gate_in_at)}</td>
                        <td data-label="Inside for" className="num" style={{ color: t.overstay ? 'var(--red)' : undefined, fontWeight: t.overstay ? 600 : 400 }}>
                          {fmtMin(t.total_min)} {t.overstay && <AlertTriangle size={14} />}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="stack">
          <div className="card">
            <div className="card-head"><h2><LogIn size={18} /> Gate entries by hour</h2></div>
            <Bars data={d.hourly.slice(Math.max(0, Math.min(firstHour < 0 ? 6 : firstHour, 6)))} labels={hours.slice(Math.max(0, Math.min(firstHour < 0 ? 6 : firstHour, 6)))} />
            <div style={{ height: 12 }} />
          </div>
          <div className="card">
            <div className="card-head"><h2><Gauge size={18} /> Last 7 days</h2></div>
            <Bars data={d.trend.map((t) => t.entries)} labels={d.trend.map((t) => t.date.split(' ')[0])} />
            <div className="legend-row" style={{ paddingTop: 10 }}>
              {d.trend.slice(-3).map((t) => <span key={t.date}>{t.date}: {t.entries} entries · avg {fmtMin(t.avg_turnaround)}</span>)}
            </div>
          </div>
          <div className="card">
            <div className="card-head"><h2><CalendarClock size={18} /> Expected arrivals</h2><Link to="/trips?status=registered" className="small">All open passes</Link></div>
            {d.expected.length === 0 ? <Empty title="No open passes" /> : (
              <div style={{ padding: '4px 0' }}>
                {d.expected.map((t) => (
                  <Link key={t.id} to={`/trips/${t.id}`} className="row between" style={{ padding: '10px 18px', color: 'inherit', textDecoration: 'none', borderBottom: '1px solid var(--line)' }}>
                    <div><span className="veh">{t.vehicle_no}</span><div className="muted small">{t.driver_name} · {t.purpose}</div></div>
                    <div className="small muted" style={{ textAlign: 'right' }}>{t.expected_arrival ? fmtTime(t.expected_arrival) : 'Any time'}<div className="mono">#{t.code}</div></div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  )
}
