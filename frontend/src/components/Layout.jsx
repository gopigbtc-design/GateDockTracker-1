import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  AlertTriangle, Building2, ClipboardList, FileBarChart, KeyRound, LayoutDashboard, LogOut, Menu, PanelLeftClose,
  PanelLeft, Plus, ScanLine, Settings, ShieldCheck, Truck, UserCog, Users, Warehouse,
} from 'lucide-react'
import { can, useApp } from '../lib/app'
import { ROLE_LABEL } from '../lib/format'

function NavItem({ to, icon: Icon, label, onClick }) {
  return (
    <NavLink to={to} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} onClick={onClick} title={label}>
      <Icon size={19} /><span>{label}</span>
    </NavLink>
  )
}

export default function Layout() {
  const { user, config, logout, licenseBlock } = useApp()
  const [open, setOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem('gdt.collapsed') === '1' } catch { return false } })
  const [menu, setMenu] = useState(false)
  const nav = useNavigate()
  const loc = useLocation()
  const menuRef = useRef(null)
  const r = user.role

  useEffect(() => { setOpen(false); setMenu(false) }, [loc.pathname])
  useEffect(() => {
    const close = (e) => { if (menuRef.current && !menuRef.current.contains(e.target)) setMenu(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const toggleSidebar = () => {
    if (window.matchMedia('(max-width: 860px)').matches) setOpen((o) => !o)
    else {
      setCollapsed((c) => { try { localStorage.setItem('gdt.collapsed', c ? '0' : '1') } catch { /* ignore */ } return !c })
    }
  }
  const lic = config?.license
  const initials = (user.full_name || user.username).split(' ').map((x) => x[0]).slice(0, 2).join('').toUpperCase()

  return (
    <div className={`shell ${open ? 'open' : ''} ${collapsed ? 'collapsed' : ''}`}>
      <header className="topbar">
        <button className="icon-btn" aria-label="Toggle menu" onClick={toggleSidebar} data-testid="menu-toggle">
          {collapsed ? <PanelLeft size={22} className="hide-sm" /> : <PanelLeftClose size={22} className="hide-sm" />}
          <Menu size={22} className="only-sm" />
        </button>
        <img className="client-logo" src={config?.logos?.client || '/api/public/logo/client'} alt={config?.company_name || 'Client logo'} />
        <span className="divider" />
        <div className="plant"><b>{config?.company_name}</b><span>{config?.plant_name} · Gate &amp; Dock Tracker</span></div>
        <div className="grow" />
        <img className="isens-logo" src={config?.logos?.isens || '/api/public/logo/isens'} alt="iSENS" />
        <div style={{ position: 'relative' }} ref={menuRef}>
          <button className="avatar-btn" onClick={() => setMenu((m) => !m)} aria-label="Profile menu" data-testid="profile-btn">
            <span className="avatar">{initials}</span>
            <span className="avatar-meta"><b>{user.full_name}</b><span>{ROLE_LABEL[r]}</span></span>
          </button>
          {menu && (
            <div className="menu" role="menu">
              <div style={{ padding: '8px 12px' }}><b>{user.full_name}</b><div className="muted small">@{user.username} · {ROLE_LABEL[r]}</div></div>
              <div className="sep" />
              <button onClick={() => nav('/profile')}><UserCog size={17} /> My profile &amp; password</button>
              {can.owner(r) && <button onClick={() => nav('/license')}><KeyRound size={17} /> License</button>}
              <div className="sep" />
              <button onClick={logout} data-testid="logout"><LogOut size={17} /> Sign out</button>
            </div>
          )}
        </div>
      </header>

      {lic && !lic.licensed && (
        <div className="banner red no-print"><AlertTriangle size={16} />
          <span>{lic.reason === 'expired' ? 'License expired — the application is in read-only mode.' : lic.message || 'Application not activated.'}</span>
          {can.owner(r) ? <a href="/license" onClick={(e) => { e.preventDefault(); nav('/license') }}>Open license page</a> : <span>Contact the owner.</span>}
        </div>
      )}
      {lic?.licensed && lic.expiry_warning && (
        <div className="banner no-print"><AlertTriangle size={16} />
          <span>License {lic.days_left === 0 ? 'expires today' : `expires in ${lic.days_left} day(s)`}. Renew to avoid interruption.</span>
          {can.owner(r) && <a href="/license" onClick={(e) => { e.preventDefault(); nav('/license') }}>Renew</a>}
        </div>
      )}

      <aside className="sidebar" aria-label="Main navigation">
        {can.view(r) && <NavItem to="/dashboard" icon={LayoutDashboard} label="Dashboard" />}
        {can.register(r) && <NavItem to="/register" icon={Plus} label="Register Vehicle" />}
        {can.view(r) && <NavItem to="/trips" icon={Truck} label="Vehicles & Passes" />}
        {can.scan(r) && <NavItem to="/scan" icon={ScanLine} label={r === 'security' ? 'Gate Entry Scan' : r === 'dock' ? 'Dock Scan' : 'Scan Console'} />}
        {can.view(r) && <NavItem to="/reports" icon={FileBarChart} label="Reports" />}
        {can.manage(r) && <>
          <div className="nav-group">Masters</div>
          <NavItem to="/docks" icon={Warehouse} label="Docks" />
          <NavItem to="/transporters" icon={Building2} label="Transporters" />
          <NavItem to="/users" icon={Users} label="Users & Roles" />
          <div className="nav-group">System</div>
          <NavItem to="/settings" icon={Settings} label="Settings" />
        </>}
        {can.owner(r) && <NavItem to="/license" icon={ShieldCheck} label="License" />}
        {!can.view(r) && <NavItem to="/profile" icon={ClipboardList} label="My Profile" />}
        <div className="side-foot">Gate &amp; Dock Tracker v{config?.version}<br />© {new Date().getFullYear()} GB TECH CORP</div>
      </aside>
      <div className="backdrop" onClick={() => setOpen(false)} />

      <main className="content">
        {licenseBlock && !lic?.licensed && <div className="alert alert-error" style={{ marginBottom: 16 }}><AlertTriangle size={18} /><div>{licenseBlock.detail}</div></div>}
        <Outlet />
      </main>
    </div>
  )
}
