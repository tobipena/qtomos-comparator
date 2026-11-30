import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import Button from './Button';

export type ToastMessage = { kind: 'success' | 'error' | 'info'; title: string; message: string };
type ToastValue = { show: (message: ToastMessage) => void; clear: () => void; replay: () => void; hasLast: boolean };
const ToastContext = createContext<ToastValue | null>(null);

function Toast({ message, onClose }: { message: ToastMessage; onClose: () => void }) {
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  useEffect(() => {
    if (hovered || focused) return;
    const timer = window.setTimeout(onClose, message.kind === 'error' ? 10000 : 6000);
    return () => window.clearTimeout(timer);
  }, [hovered, focused, message.kind, onClose]);
  return (
    <div className={`toast ${message.kind}`} role={message.kind === 'error' ? 'alert' : 'status'} aria-atomic="true"
      onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => setFocused(true)} onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
      <div><strong>{message.title}</strong><p>{message.message}</p></div>
      <Button variant="secondary" aria-label="Cerrar notificación" onClick={onClose}>Cerrar</Button>
    </div>
  );
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [current, setCurrent] = useState<(ToastMessage & { id: number }) | null>(null);
  const [last, setLast] = useState<ToastMessage | null>(null);
  const sequence = useRef(0);
  const close = useCallback(() => setCurrent(null), []);
  const show = useCallback((message: ToastMessage) => { setLast(message); setCurrent({ ...message, id: ++sequence.current }); }, []);
  const clear = useCallback(() => { setCurrent(null); setLast(null); }, []);
  const replay = useCallback(() => { if (last) show(last); }, [last, show]);
  const value = useMemo(() => ({ show, clear, replay, hasLast: last !== null }), [show, clear, replay, last]);
  return <ToastContext.Provider value={value}>{children}<div className="toast-viewport" aria-label="Notificaciones">{current && <Toast key={current.id} message={current} onClose={close} />}</div></ToastContext.Provider>;
}

export function useToast() {
  const value = useContext(ToastContext);
  if (!value) throw new Error('useToast requiere ToastProvider.');
  return value;
}
