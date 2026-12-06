import { useState } from 'react';
import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Logo } from './Login.jsx';
import { api } from './api.js';
import { LANGS, useI18n } from './i18n.jsx';
import { VoiceAssistant } from './Voice.jsx';

const I = (d) => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>;
export const icons = {
  home: I('M3 11l9-8 9 8M5 10v10h14V10'), heart: I('M12 21s-7-4.500-9-9a5 5 0 0 1 9-3 5 5 0 0 1 9 3c-2 4.500-9 9-9 9z'),
  list: I('M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01'), leaf: I('M5 21c0-9 5-16 16-17-1 11-8 16-16 17zM5 21l8-8'),
  cal: I('M4 6h16v14H4zM4 10h16M8 3v4M16 3v4'), user: I('M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6'),
  users: I('M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M17 3a4 4 0 0 1 0 8M22 21c0-3-2-5-4-5.500'),
  shield: I('M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6z'), log: I('M4 4h16v16H4zM8 9h8M8 13h8M8 17h5'),
  qr: I('M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 14h2v6h-4M14 18v2'),
  link: I('M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1'),
};

function LangSelect() {
  const { lang, setLang, t } = useI18n();
  const change = (l) => { setLang(l); api('/auth/me', { method: 'PUT', body: { preferred_language: l } }).catch(() => {}); };  // saved to the account
  return <label className="langsel"><span className="sr">{t('Language')}</span><select value={lang} onChange={(e) => change(e.target.value)} aria-label={t('Language')}>{LANGS.map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></label>;
}

export default function Shell({ user, nav, pages, onLogout, base }) {
  const [open, setOpen] = useState(false);
  const { t } = useI18n();
  const loc = useLocation();
  return (
    <div className="shell">
      <aside className={'side' + (open ? ' open' : '')}>
        <div className="brand"><Logo /> GlucoGuard</div>
        <nav aria-label="Main">
          {nav.map(([to, label, icon]) => (
            <NavLink key={to} to={`${base}/${to}`} className="nav" onClick={() => setOpen(false)}>{icons[icon]}{t(label)}</NavLink>
          ))}
        </nav>
        <div className="me">
          <div><b>{user.full_name}</b><small className="muted">{t(user.role[0].toUpperCase() + user.role.slice(1) + ' account')}</small></div>
          <LangSelect />
          <button className="btn sm" onClick={onLogout}>{t('Sign out')}</button>
        </div>
      </aside>
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <div>
        <div className="topbar"><div className="brand"><Logo /> GlucoGuard</div><button className="btn sm" onClick={() => setOpen(true)} aria-label="Open menu">{t('Menu')}</button></div>
        <main className="main" key={loc.pathname}>
          <Routes>
            {Object.entries(pages).map(([path, El]) => <Route key={path} path={path} element={<El user={user} />} />)}
            <Route path="*" element={<Navigate to={`${base}/${nav[0][0]}`} replace />} />
          </Routes>
        </main>
      </div>
      <VoiceAssistant nav={nav} base={base} />
    </div>
  );
}
