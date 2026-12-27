import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, auth, on } from './api'

const AppCtx = createContext(null)
export const useApp = () => useContext(AppCtx)

export const can = {
  register: (r) => ['owner', 'admin', 'operator'].includes(r),
  view: (r) => ['owner', 'admin', 'operator', 'viewer'].includes(r),
  scan: (r) => ['owner', 'admin', 'security', 'dock'].includes(r),
  manage: (r) => ['owner', 'admin'].includes(r),
  owner: (r) => r === 'owner',
}

export const homeFor = (role) => (['security', 'dock'].includes(role) ? '/scan' : '/dashboard')

export function AppProvider({ children }) {
  const [user, setUser] = useState(auth.user)
  const [config, setConfig] = useState(null)
  const [licenseBlock, setLicenseBlock] = useState(null)

  const loadConfig = useCallback(async () => {
    try { setConfig(await api('/api/public/config')) } catch { /* offline */ }
  }, [])

  useEffect(() => { loadConfig() }, [loadConfig])

  const logout = useCallback(() => { auth.clear(); setUser(null) }, [])

  useEffect(() => on('unauthorized', logout), [logout])
  useEffect(() => on('license', (d) => setLicenseBlock(d || { detail: 'License required' })), [])

  // validate the stored session on start
  useEffect(() => {
    if (!auth.token) return
    api('/api/auth/me').then((u) => { auth.setUser(u); setUser(u) }).catch(() => {})
  }, [])

  const login = (token, u) => { auth.set(token, u); setUser(u); setLicenseBlock(null) }
  const updateUser = (u) => { auth.setUser(u); setUser(u) }

  return (
    <AppCtx.Provider value={{ user, config, loadConfig, login, logout, updateUser, licenseBlock, setLicenseBlock }}>
      {children}
    </AppCtx.Provider>
  )
}
