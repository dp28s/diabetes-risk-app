import { useCallback, useEffect, useState } from 'react';
import { errMsg } from './api.js';
import { useT } from './i18n.jsx';

export function useLoad(fn, deps = []) {
  const [s, set] = useState({ data: null, loading: true, error: null });
  const load = useCallback(() => {
    set((x) => ({ ...x, loading: true }));
    fn().then((d) => set({ data: d, loading: false, error: null }))
        .catch((e) => set({ data: null, loading: false, error: errMsg(e) }));
  }, deps); // eslint-disable-line
  useEffect(() => { load(); }, [load]);
  return { ...s, reload: load };
}

export const fmtDate = (s) => (s ? new Date(s + (s.endsWith('Z') ? '' : 'Z')).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '—');
// Appointment times are saved exactly as the doctor typed them (no time zone), so show them without shifting.
export const fmtAppt = (s) => (s ? new Date(s.replace(/Z$/, '')).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '—');
export const fmtDay = (s) => (s ? new Date(s + 'T00:00').toLocaleDateString([], { dateStyle: 'medium' }) : '—');

// Plain strings are translated automatically (English text is the key); other content is shown unchanged.
const useTT = () => { const t = useT(); return (x) => (typeof x === 'string' ? t(x) : x); };

export const Card = ({ title, action, children, className = '' }) => {
  const tt = useTT();
  return (
    <section className={'card ' + className}>
      {(title || action) && <header className="card-head"><h2>{tt(title)}</h2>{action}</header>}
      {children}
    </section>
  );
};

export const Alert = ({ kind = 'error', children }) => {
  const tt = useTT();
  return children ? <div className={'alert ' + kind} role="alert">{tt(children)}</div> : null;
};

export const Loading = () => { const t = useT(); return <div className="loading"><span className="spinner" /> {t('Loading…')}</div>; };
export const Empty = ({ children }) => { const tt = useTT(); return <p className="empty">{tt(children)}</p>; };
export const Badge = ({ kind, children }) => { const tt = useTT(); return <span className={'badge ' + (kind || children)}>{tt(children)}</span>; };

export const Stat = ({ label, value, hint }) => {
  const tt = useTT();
  return <div className="card stat"><span className="stat-label">{tt(label)}</span><strong>{tt(value)}</strong>{hint && <small>{tt(hint)}</small>}</div>;
};

export const Field = ({ label, hint, children }) => {
  const tt = useTT();
  return <label className="field"><span>{tt(label)}{hint && <em>{tt(hint)}</em>}</span>{children}</label>;
};

export function Gauge({ p, level }) {
  const t = useT();
  const L = Math.PI * 70;
  return (
    <div className={'gauge ' + level}>
      <svg viewBox="0 0 180 100" role="img" aria-label={`${Math.round(p * 100)}% · ${t(level + ' risk')}`}>
        <path d="M20 90 A70 70 0 0 1 160 90" className="g-track" />
        <path d="M20 90 A70 70 0 0 1 160 90" className="g-fill" strokeDasharray={L} strokeDashoffset={L * (1 - p)} />
      </svg>
      <div className="g-val"><strong>{Math.round(p * 100)}%</strong><span>{t(level + ' risk')}</span></div>
    </div>
  );
}

const DISCLAIMER = 'This is an estimate from a machine-learning model trained on a small educational dataset (adult women of Pima heritage). It is not a medical diagnosis and does not replace evaluation by a doctor.';
export const Disclaimer = () => {
  const t = useT();
  const full = t(DISCLAIMER), phrase = t('not a medical diagnosis'), i = full.indexOf(phrase);
  return <p className="disclaimer">{i < 0 ? full : <>{full.slice(0, i)}<b>{phrase}</b>{full.slice(i + phrase.length)}</>}</p>;
};