import { useState } from 'react';
import { api, errMsg, setToken } from './api.js';
import { Alert, Field } from './ui.jsx';
import { LANGS, useI18n } from './i18n.jsx';

const DEMOS = [
  ['admin@demo.local', 'Admin'], ['doctor1@demo.local', 'Doctor'], ['patient1@demo.local', 'Patient'],
];
const DEMO_PASSWORD = 'Demo@12345';

export const Logo = () => (
  <span className="logo" aria-hidden><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round"><path d="M12 3c3.5 4.2 6 7 6 10.2A6 6 0 0 1 6 13.2C6 10 8.5 7.200 12 3z"/></svg></span>
);

export default function Login({ onLogin }) {
  const { t, lang, setLang } = useI18n();
  const [picked, setPicked] = useState(false);   // true if the person chose a language on this page
  const [mode, setMode] = useState('login');
  const [f, setF] = useState({ full_name: '', email: '', password: '', role: 'patient' });
  const [err, setErr] = useState(''); const [ok, setOk] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault(); setErr(''); setOk(''); setBusy(true);
    try {
      if (mode === 'register') {
        const r = await api('/auth/register', { method: 'POST', body: f });
        setOk(r.message); setMode('login');
      } else {
        const r = await api('/auth/login', { method: 'POST', body: { email: f.email, password: f.password } });
        setToken(r.access_token);
        let u = r.user;
        // A language chosen on the login page wins over the saved one, and is saved to the account.
        if (picked && lang !== u.preferred_language) { try { u = (await api('/auth/me', { method: 'PUT', body: { preferred_language: lang } })).user; } catch { /* keep going */ } }
        onLogin(u);
      }
    } catch (x) { setErr(errMsg(x)); } finally { setBusy(false); }
  }

  return (
    <main className="auth">
      <div className="auth-hero">
        <div className="brand"><Logo /> GlucoGuard</div>
        <div>
          <h1>{t('Know your diabetes risk early.')}</h1>
          <p>{t('Enter a few health measurements, get an estimate from a machine-learning model, and follow a care plan written by your own doctor.')}</p>
        </div>
        <ul><li>{t('Risk estimates saved to your private history')}</li><li>{t('Diet plans and appointments from your doctor')}</li><li>{t('Daily food, activity and sleep tracking')}</li></ul>
      </div>
      <div className="auth-panel">
        <label className="langsel"><span className="sr">{t('Language')}</span><select value={lang} onChange={(e) => { setLang(e.target.value); setPicked(true); }} aria-label={t('Language')}>{LANGS.map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></label>
        <div className="card">
          <h1 style={{ fontSize: 22 }}>{t('Welcome')}</h1>
          <p className="muted" style={{ margin: '4px 0 18px' }}>{t('Sign in or create an account to continue.')}</p>
          <div className="tabs" role="tablist">
            <button type="button" className={mode === 'login' ? 'on' : ''} onClick={() => { setMode('login'); setErr(''); }}>{t('Sign in')}</button>
            <button type="button" className={mode === 'register' ? 'on' : ''} onClick={() => { setMode('register'); setErr(''); }}>{t('Create account')}</button>
          </div>
          <form onSubmit={submit} noValidate>
            <Alert>{err}</Alert><Alert kind="ok">{ok}</Alert>
            {mode === 'register' && <Field label="Full name"><input value={f.full_name} onChange={set('full_name')} autoComplete="name" required /></Field>}
            <Field label="Email"><input type="email" value={f.email} onChange={set('email')} autoComplete="email" required /></Field>
            <Field label="Password" hint={mode === 'register' ? '8+ characters, letters and numbers' : ''}>
              <input type="password" value={f.password} onChange={set('password')} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required />
            </Field>
            {mode === 'register' && (
              <Field label="I am a"><select value={f.role} onChange={set('role')}><option value="patient">{t('Patient')}</option><option value="doctor">{t('Doctor (needs admin approval)')}</option></select></Field>
            )}
            <button className="btn primary block" disabled={busy}>{busy ? t('Please wait…') : mode === 'login' ? t('Sign in') : t('Create account')}</button>
          </form>
        </div>
        <div className="card">
          <p style={{ fontWeight: 500 }}>{t('Demo accounts')} <span className="muted">({t('sample data · password:')} {DEMO_PASSWORD})</span></p>
          {DEMOS.map(([email, role]) => (
            <button key={email} type="button" className="demo-row" onClick={() => { setMode('login'); setF({ ...f, email, password: DEMO_PASSWORD }); }}>
              <span>{email}</span><small>{t(role)}</small>
            </button>
          ))}
        </div>
      </div>
    </main>
  );
}
