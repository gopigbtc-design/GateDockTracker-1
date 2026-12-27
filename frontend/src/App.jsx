import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { can, homeFor, useApp } from './lib/app'
import Dashboard from './pages/Dashboard'
import Docks from './pages/Docks'
import GatePass from './pages/GatePass'
import License from './pages/License'
import Login from './pages/Login'
import Profile from './pages/Profile'
import Register from './pages/Register'
import Reports from './pages/Reports'
import Scan from './pages/Scan'
import Settings from './pages/Settings'
import Transporters from './pages/Transporters'
import TripDetail from './pages/TripDetail'
import Trips from './pages/Trips'
import Users from './pages/Users'

function Guard({ allow, children }) {
  const { user } = useApp()
  if (!user) return <Navigate to="/login" replace />
  if (allow && !allow(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return children
}

export default function App() {
  const { user } = useApp()
  const loc = useLocation()
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace state={{ from: loc.pathname }} />} />
      </Routes>
    )
  }
  if (user.must_change_password && loc.pathname !== '/profile') return <Navigate to="/profile" replace />
  return (
    <Routes>
      <Route path="/login" element={<Navigate to={homeFor(user.role)} replace />} />
      <Route path="/trips/:id/pass" element={<Guard allow={can.view}><GatePass /></Guard>} />
      <Route element={<Layout />}>
        <Route path="/" element={<Navigate to={homeFor(user.role)} replace />} />
        <Route path="/dashboard" element={<Guard allow={can.view}><Dashboard /></Guard>} />
        <Route path="/register" element={<Guard allow={can.register}><Register /></Guard>} />
        <Route path="/trips" element={<Guard allow={can.view}><Trips /></Guard>} />
        <Route path="/trips/:id" element={<Guard><TripDetail /></Guard>} />
        <Route path="/trips/:id/edit" element={<Guard allow={can.register}><Register /></Guard>} />
        <Route path="/scan" element={<Guard allow={can.scan}><Scan /></Guard>} />
        <Route path="/reports" element={<Guard allow={can.view}><Reports /></Guard>} />
        <Route path="/docks" element={<Guard allow={can.manage}><Docks /></Guard>} />
        <Route path="/transporters" element={<Guard allow={can.manage}><Transporters /></Guard>} />
        <Route path="/users" element={<Guard allow={can.manage}><Users /></Guard>} />
        <Route path="/settings" element={<Guard allow={can.manage}><Settings /></Guard>} />
        <Route path="/settings/:tab" element={<Guard allow={can.manage}><Settings /></Guard>} />
        <Route path="/license" element={<Guard><License /></Guard>} />
        <Route path="/profile" element={<Guard><Profile /></Guard>} />
        <Route path="*" element={<Navigate to={homeFor(user.role)} replace />} />
      </Route>
    </Routes>
  )
}
