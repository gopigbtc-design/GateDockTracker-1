import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react'
import { STATUS } from './format'

/* ---------------- toasts ---------------- */
const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((message, tone = 'ok', ms = 4200) => {
    const id = Math.random().toString(36).slice(2)
    setItems((x) => [...x, { id, message, tone }])
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), ms)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast toast-${t.tone}`}>
            {t.tone === 'error' ? <AlertTriangle size={18} /> : t.tone === 'info' ? <Info size={18} /> : <CheckCircle2 size={18} />}
            <span>{t.message}</span>
            <button className="icon-btn sm" aria-label="Close" onClick={() => setItems((x) => x.filter((i) => i.id !== t.id))}><X size={16} /></button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}

/* ---------------- modal ---------------- */
export function Modal({ title, onClose, children, footer, wide }) {
  const ref = useRef(null)
  useEffect(() => {
    const k = (e) => { if (e.key === 'Escape') onClose?.() }
    window.addEventListener('keydown', k)
    const el = ref.current?.querySelector('input,select,textarea,button.btn')
    el?.focus()
    return () => window.removeEventListener('keydown', k)
  }, [onClose])
  return (
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose?.() }}>
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} ref={ref}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" aria-label="Close" onClick={onClose}><X size={20} /></button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}

const ConfirmCtx = createContext(null)
export const useConfirm = () => useContext(ConfirmCtx)
export function ConfirmProvider({ children }) {
  const [state, setState] = useState(null)
  const confirm = useCallback((opts) => new Promise((resolve) => setState({ ...opts, resolve })), [])
  const close = (v) => { state?.resolve(v); setState(null) }
  return (
    <ConfirmCtx.Provider value={confirm}>
      {children}
      {state && (
        <Modal title={state.title || 'Please confirm'} onClose={() => close(false)}
          footer={<>
            <button className="btn ghost" onClick={() => close(false)}>Cancel</button>
            <button className={`btn ${state.danger ? 'danger' : 'primary'}`} onClick={() => close(true)}>{state.ok || 'Confirm'}</button>
          </>}>
          <p className="muted">{state.message}</p>
        </Modal>
      )}
    </ConfirmCtx.Provider>
  )
}

/* ---------------- small components ---------------- */
export const StatusBadge = ({ status }) => {
  const s = STATUS[status] || { label: status, tone: 'grey' }
  return <span className={`badge tone-${s.tone}`}><i />{s.label}</span>
}

export const Spinner = ({ label }) => <div className="spinner-wrap"><div className="spinner" />{label && <span>{label}</span>}</div>

export function Empty({ icon: Icon, title, text, action }) {
  return (
    <div className="empty">
      {Icon && <div className="empty-ic"><Icon size={28} /></div>}
      <b>{title}</b>
      {text && <p>{text}</p>}
      {action}
    </div>
  )
}

export function Field({ label, hint, error, required, children, className = '' }) {
  return (
    <label className={`field ${className} ${error ? 'has-error' : ''}`}>
      <span className="field-label">{label}{required && <em> *</em>}</span>
      {children}
      {error ? <span className="field-error">{error}</span> : hint ? <span className="field-hint">{hint}</span> : null}
    </label>
  )
}

export function Toggle({ checked, onChange, label, disabled }) {
  return (
    <label className={`toggle ${disabled ? 'disabled' : ''}`}>
      <input type="checkbox" checked={!!checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span className="track"><span className="thumb" /></span>
      {label && <span>{label}</span>}
    </label>
  )
}

export function Kpi({ icon: Icon, label, value, sub, tone = 'indigo', onClick }) {
  return (
    <div className={`kpi tone-${tone} ${onClick ? 'clickable' : ''}`} onClick={onClick} role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined} onKeyDown={(e) => { if (onClick && e.key === 'Enter') onClick() }}>
      <div className="kpi-ic">{Icon && <Icon size={20} />}</div>
      <div className="kpi-body"><span className="kpi-label">{label}</span><b className="kpi-value">{value ?? '—'}</b>{sub && <span className="kpi-sub">{sub}</span>}</div>
    </div>
  )
}

export function PageHead({ title, subtitle, actions, back }) {
  return (
    <div className="page-head">
      <div className="page-title">
        {back}
        <div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  )
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={value === t.value} className={`tab ${value === t.value ? 'on' : ''}`}
          onClick={() => onChange(t.value)}>{t.icon && <t.icon size={16} />}{t.label}</button>
      ))}
    </div>
  )
}

export function useInterval(fn, ms, deps = []) {
  const saved = useRef(fn)
  useEffect(() => { saved.current = fn }, [fn])
  useEffect(() => {
    if (!ms) return undefined
    const id = setInterval(() => saved.current(), ms)
    return () => clearInterval(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ms, ...deps])
}

export function Alert({ tone = 'info', children, icon = true }) {
  return <div className={`alert alert-${tone}`}>{icon && (tone === 'info' ? <Info size={18} /> : <AlertTriangle size={18} />)}<div>{children}</div></div>
}
