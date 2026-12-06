import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, errMsg } from './api.js';
import { useT } from './i18n.jsx';
import { useVoice } from './Voice.jsx';
import { PatientReports, ReportDetail } from './Reports.jsx';
import { Alert, Badge, Card, Disclaimer, Empty, Field, Gauge, Loading, Stat, fmtAppt, fmtDate, fmtDay, useLoad } from './ui.jsx';

export const patientNav = [
  ['overview', 'Overview', 'home'], ['risk-check', 'Risk check', 'heart'], ['history', 'History', 'list'],
  ['daily-log', 'Daily log', 'log'], ['diet-plan', 'Diet plan', 'leaf'], ['appointments', 'Appointments', 'cal'],
  ['reports', 'Review reports', 'qr'], ['profile', 'My profile', 'user'],
];

const Head = ({ title, sub }) => { const t = useT(); return <div className="page-head"><h1>{t(title)}</h1>{sub && <p>{t(sub)}</p>}</div>; };
const Wait = ({ s, children }) => (s.loading && !s.data ? <Loading /> : s.error ? <Alert>{s.error}</Alert> : children);

function TrendChart({ rows }) {
  const t = useT();
  const data = [...rows].reverse().map((p) => ({ d: new Date(p.created_at + 'Z').toLocaleDateString([], { month: 'short', day: 'numeric' }), risk: Math.round(p.probability * 100) }));
  if (data.length < 2) return <Empty>Run at least two risk checks to see a trend.</Empty>;
  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={data} margin={{ left: -18, right: 8, top: 8 }}>
        <CartesianGrid stroke="#e8efed" vertical={false} /><XAxis dataKey="d" tickLine={false} fontSize={12} />
        <YAxis domain={[0, 100]} unit="%" tickLine={false} axisLine={false} fontSize={12} />
        <Tooltip formatter={(v) => [v + '%', t('Risk')]} /><Line dataKey="risk" stroke="#007f66" strokeWidth={3} dot={{ r: 4 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

function Overview({ user }) {
  const t = useT();
  const pr = useLoad(() => api('/patient/predictions'));
  const ap = useLoad(() => api('/patient/appointments'));
  const dp = useLoad(() => api('/patient/diet-plans'));
  const last = pr.data?.predictions?.[0];
  const next = ap.data?.appointments?.filter((a) => a.status === 'upcoming').sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))[0];
  const plan = dp.data?.diet_plans?.find((p) => p.status === 'active');
  return (
    <>
      <Head title={`${t('Hello')}, ${user.full_name.split(' ')[0]}`} sub="Here is where your health tracking stands." />
      <div className="stack">
        <div className="grid g4">
          <Stat label="Risk checks done" value={pr.data?.predictions.length ?? '–'} />
          <Stat label="Latest risk level" value={last ? <Badge>{last.risk_level}</Badge> : '—'} hint={last && fmtDate(last.created_at)} />
          <Stat label="Next appointment" value={next ? fmtDay(next.scheduled_at.slice(0, 10)) : 'None'} hint={next?.reason} />
          <Stat label="Diet plan" value={plan ? 'Active' : 'Not yet'} hint={plan?.title || 'Your doctor adds this'} />
        </div>
        <div className="grid g2">
          <Card title="Risk over time" action={<Link className="btn sm" to="../risk-check">{t('New check')}</Link>}>
            {pr.loading ? <Loading /> : <TrendChart rows={pr.data?.predictions || []} />}
          </Card>
          <Card title="Latest estimate">
            {last ? <><Gauge p={last.probability} level={last.risk_level} /><div style={{ marginTop: 14 }}><Disclaimer /></div></> : <Empty>No estimate yet. Start with a risk check.</Empty>}
          </Card>
        </div>
      </div>
    </>
  );
}

const FIELDS = [
  ['pregnancies', 'Pregnancies', 'number of times', 0, 20, true], ['glucose', 'Glucose', 'mg/dL', 40, 400, true],
  ['bmi', 'BMI', 'kg/m²', 10, 70, true], ['age', 'Age', 'years', 1, 120, true],
  ['blood_pressure', 'Blood pressure (lower number)', 'mmHg · optional', 30, 200, false],
  ['skin_thickness', 'Skin-fold thickness', 'mm · optional', 1, 100, false],
  ['insulin', 'Insulin (2-hour)', 'µU/mL · optional', 1, 1000, false],
  ['diabetes_pedigree', 'Family-history score', '0–3 · optional', 0, 3, false],
];

function RiskCheck() {
  const t = useT();
  const voice = useVoice();
  const [v, setV] = useState({}); const [errs, setErrs] = useState({}); const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false); const [res, setRes] = useState(null); const [byVoice, setByVoice] = useState([]);

  // The voice assistant can fill fields, but it never submits: the person checks the values and presses the button.
  useEffect(() => voice.register((k, val) => {
    setV((p) => ({ ...p, [k]: String(val) }));
    setByVoice((p) => (p.includes(k) ? p : [...p, k]));
  }), []); // eslint-disable-line

  async function submit(e) {
    e.preventDefault(); setErr(''); setRes(null);
    const fe = {};
    FIELDS.forEach(([k, , , lo, hi, req]) => {
      const x = v[k];
      if (x === undefined || x === '') { if (req) fe[k] = t('Required'); return; }
      if (isNaN(Number(x)) || Number(x) < lo || Number(x) > hi) fe[k] = `${t('Enter')} ${lo}–${hi}`;
    });
    setErrs(fe); if (Object.keys(fe).length) return;
    setBusy(true);
    try { setRes(await api('/patient/predict', { method: 'POST', body: v })); setByVoice([]); } catch (x) { setErr(errMsg(x)); } finally { setBusy(false); }
  }

  return (
    <>
      <Head title="Risk check" sub="Enter recent measurements. Leave optional fields blank if you do not know them." />
      <div className="grid g-form" style={{ alignItems: 'start' }}>
        <Card title="Your measurements">
          <form onSubmit={submit} noValidate>
            <Alert>{err}</Alert>
            {byVoice.length > 0 && <div className="alert info">{t('Filled by voice. Please check these values before submitting:')} {byVoice.map((k) => t(FIELDS.find((f) => f[0] === k)[1])).join(', ')}</div>}
            <div className="form-grid">
              {FIELDS.map(([k, label, hint, lo, hi, req]) => (
                <Field key={k} label={t(label) + (req ? ' *' : '')} hint={t(hint)}>
                  <input type="number" step="any" inputMode="decimal" min={lo} max={hi} value={v[k] ?? ''} aria-invalid={!!errs[k]}
                    onChange={(e) => { setV({ ...v, [k]: e.target.value }); setByVoice((p) => p.filter((x) => x !== k)); }} />
                  {errs[k] && <small style={{ color: 'var(--red)' }}>{errs[k]}</small>}
                </Field>
              ))}
            </div>
            <button className="btn primary" disabled={busy}>{busy ? t('Calculating…') : t('Get my estimate')}</button>
          </form>
        </Card>
        <Card title="Result">
          {res ? (
            <>
              <Gauge p={res.prediction.probability} level={res.prediction.risk_level} />
              <p style={{ textAlign: 'center', margin: '14px 0' }}>{t('Saved to your history ·')} {fmtDate(res.prediction.created_at)}</p>
              <Disclaimer />
            </>
          ) : <><Empty>Your estimate will appear here.</Empty><div style={{ marginTop: 14 }}><Disclaimer /></div></>}
        </Card>
      </div>
    </>
  );
}

function History() {
  const t = useT();
  const s = useLoad(() => api('/patient/predictions'));
  return (
    <>
      <Head title="Prediction history" sub="Every estimate you have run, newest first." />
      <Wait s={s}>
        <div className="stack">
          <Card title="Trend"><TrendChart rows={s.data?.predictions || []} /></Card>
          <Card title="All estimates">
            {!s.data?.predictions.length ? <Empty>No estimates yet.</Empty> : (
              <div className="table-wrap"><table>
                <thead><tr><th>{t('Date')}</th><th>{t('Risk')}</th><th>{t('Level')}</th><th>{t('Glucose')}</th><th>{t('BMI')}</th><th>{t('Age')}</th></tr></thead>
                <tbody>{s.data.predictions.map((p) => (
                  <tr key={p.id}><td>{fmtDate(p.created_at)}</td><td>{Math.round(p.probability * 100)}%</td><td><Badge>{p.risk_level}</Badge></td>
                    <td>{p.inputs.glucose ?? '—'}</td><td>{p.inputs.bmi ?? '—'}</td><td>{p.inputs.age ?? '—'}</td></tr>))}</tbody>
              </table></div>
            )}
            <div style={{ marginTop: 14 }}><Disclaimer /></div>
          </Card>
        </div>
      </Wait>
    </>
  );
}

function DailyLog() {
  const t = useT();
  const today = new Date().toISOString().slice(0, 10);
  const s = useLoad(() => api('/patient/logs'));
  const [f, setF] = useState({ log_date: today }); const [err, setErr] = useState(''); const [ok, setOk] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function save(e) {
    e.preventDefault(); setErr(''); setOk(''); setBusy(true);
    try { await api('/patient/logs', { method: 'POST', body: f }); setOk('Log saved.'); setF({ log_date: today }); s.reload(); }
    catch (x) { setErr(errMsg(x)); } finally { setBusy(false); }
  }
  return (
    <>
      <Head title="Daily log" sub="Meals, movement and sleep. Your doctor can review these." />
      <div className="stack">
        <Card title="Add today's entry">
          <form onSubmit={save}>
            <Alert>{err}</Alert><Alert kind="ok">{ok}</Alert>
            <div className="form-grid">
              <Field label="Date"><input type="date" max={today} value={f.log_date} onChange={set('log_date')} required /></Field>
              <Field label="Steps walked"><input type="number" min="0" value={f.walking_steps ?? ''} onChange={set('walking_steps')} /></Field>
              <Field label="Exercise" hint="minutes"><input type="number" min="0" value={f.exercise_minutes ?? ''} onChange={set('exercise_minutes')} /></Field>
              <Field label="Sleep" hint="hours"><input type="number" step="0.5" min="0" max="24" value={f.sleep_hours ?? ''} onChange={set('sleep_hours')} /></Field>
            </div>
            <Field label="Meals and food preferences"><textarea value={f.meal_details ?? ''} onChange={set('meal_details')} placeholder={t('Breakfast, lunch, dinner, snacks…')} /></Field>
            <button className="btn primary" disabled={busy}>{busy ? t('Saving…') : t('Save entry')}</button>
          </form>
        </Card>
        <Wait s={s}>
          <Card title="Past entries">
            {!s.data?.logs.length ? <Empty>No entries yet. Add your first one above.</Empty> : (
              <div className="table-wrap"><table>
                <thead><tr><th>{t('Date')}</th><th>{t('Steps')}</th><th>{t('Exercise')}</th><th>{t('Sleep')}</th><th>{t('Meals')}</th></tr></thead>
                <tbody>{s.data.logs.map((l) => (<tr key={l.id}><td>{fmtDay(l.log_date)}</td><td>{l.walking_steps ?? '—'}</td>
                  <td>{l.exercise_minutes != null ? l.exercise_minutes + ' ' + t('minutes') : '—'}</td><td>{l.sleep_hours != null ? l.sleep_hours + ' ' + t('hours') : '—'}</td><td>{l.meal_details || '—'}</td></tr>))}</tbody>
              </table></div>
            )}
          </Card>
        </Wait>
      </div>
    </>
  );
}

// Doctor-written text is shown exactly as written (never machine-translated); only the labels around it are translated.
export const PlanView = ({ p }) => {
  const t = useT();
  return (
    <>
      <div className="row" style={{ marginBottom: 8 }}><Badge>{p.status}</Badge><span className="muted">{t('Version')} {p.version} · {fmtDate(p.created_at)}</span></div>
      <div className="plan-block"><h3>{t('Meal suggestions')}</h3>{p.meal_suggestions}</div>
      {p.precautions && <div className="plan-block"><h3>{t('Precautions')}</h3>{p.precautions}</div>}
      {p.lifestyle_recommendations && <div className="plan-block"><h3>{t('Lifestyle')}</h3>{p.lifestyle_recommendations}</div>}
    </>
  );
};

function DietPlan() {
  const s = useLoad(() => api('/patient/diet-plans'));
  const n = useLoad(() => api('/patient/notes'));
  const active = s.data?.diet_plans.find((p) => p.status === 'active');
  const old = s.data?.diet_plans.filter((p) => p.status !== 'active') || [];
  return (
    <>
      <Head title="Diet plan" sub="Written by your doctor. You can read it but not edit it." />
      <Wait s={s}>
        <div className="stack">
          <Card title={active ? active.title : 'Current plan'}>{active ? <PlanView p={active} /> : <Empty>Your doctor has not shared a plan yet.</Empty>}</Card>
          {n.data?.notes.length > 0 && <Card title="Notes from your doctor">{n.data.notes.map((x) => <div className="plan-block" key={x.id}><h3>{fmtDate(x.created_at)}</h3>{x.note}</div>)}</Card>}
          {old.length > 0 && <Card title="Earlier versions">{old.map((p) => <div key={p.id}><h3 style={{ fontSize: 15 }}>{p.title}</h3><PlanView p={p} /></div>)}</Card>}
        </div>
      </Wait>
    </>
  );
}

export function ApptTable({ rows }) {
  const t = useT();
  return !rows.length ? <Empty>No appointments.</Empty> : (
    <div className="table-wrap"><table>
      <thead><tr><th>{t('When')}</th><th>{t('Reason')}</th><th>{t('Status')}</th><th>{t('Instructions')}</th></tr></thead>
      <tbody>{rows.map((a) => <tr key={a.id}><td>{fmtAppt(a.scheduled_at)}</td><td>{a.reason}</td><td><Badge>{a.status}</Badge></td><td>{a.followup_instructions || '—'}</td></tr>)}</tbody>
    </table></div>
  );
}

function Appointments() {
  const s = useLoad(() => api('/patient/appointments'));
  const rows = s.data?.appointments || [];
  return (
    <>
      <Head title="Appointments" sub="Scheduled by your doctor." />
      <Wait s={s}><div className="stack">
        <Card title="Upcoming"><ApptTable rows={rows.filter((a) => a.status === 'upcoming')} /></Card>
        <Card title="Previous"><ApptTable rows={rows.filter((a) => a.status !== 'upcoming')} /></Card>
      </div></Wait>
    </>
  );
}

function Profile({ user }) {
  const t = useT();
  const s = useLoad(() => api('/patient/profile'));
  const [f, setF] = useState(null); const [err, setErr] = useState(''); const [ok, setOk] = useState('');
  const p = f || s.data?.profile;
  const set = (k, val) => setF({ ...p, [k]: val });
  async function save(e) {
    e.preventDefault(); setErr(''); setOk('');
    const body = { ...p }; delete body.user_id;
    ['height_cm'].forEach((k) => { if (body[k] === '') body[k] = null; });
    try { await api('/patient/profile', { method: 'PUT', body }); setOk('Profile saved.'); } catch (x) { setErr(errMsg(x)); }
  }
  return (
    <>
      <Head title="My profile" sub={user.email} />
      <Wait s={s}>{p && (
        <Card><form onSubmit={save}>
          <Alert>{err}</Alert><Alert kind="ok">{ok}</Alert>
          <div className="form-grid">
            <Field label="Date of birth"><input type="date" value={p.date_of_birth || ''} onChange={(e) => set('date_of_birth', e.target.value)} /></Field>
            <Field label="Sex"><select value={p.sex || ''} onChange={(e) => set('sex', e.target.value || null)}><option value="">{t('Prefer not to say')}</option><option value="female">{t('Female')}</option><option value="male">{t('Male')}</option><option value="other">{t('Other')}</option></select></Field>
            <Field label="Height" hint="cm"><input type="number" value={p.height_cm ?? ''} onChange={(e) => set('height_cm', e.target.value)} /></Field>
            <Field label="Phone"><input value={p.phone || ''} onChange={(e) => set('phone', e.target.value)} /></Field>
          </div>
          <label className="check"><input type="checkbox" checked={!!p.family_history_diabetes} onChange={(e) => set('family_history_diabetes', e.target.checked)} />{t('Diabetes runs in my family')}</label>
          <Field label="Medical history"><textarea value={p.medical_history || ''} onChange={(e) => set('medical_history', e.target.value)} /></Field>
          <Field label="Current medications"><textarea value={p.medications || ''} onChange={(e) => set('medications', e.target.value)} /></Field>
          <Field label="Food preferences"><textarea value={p.food_preferences || ''} onChange={(e) => set('food_preferences', e.target.value)} /></Field>
          <button className="btn primary">{t('Save profile')}</button>
        </form></Card>)}</Wait>
    </>
  );
}

export const patientPages = { overview: Overview, 'risk-check': RiskCheck, history: History, 'daily-log': DailyLog, 'diet-plan': DietPlan, appointments: Appointments, reports: PatientReports, 'reports/:rid': ReportDetail, profile: Profile };