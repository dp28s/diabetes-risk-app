import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, errMsg } from './api.js';
import { Alert, Badge, Card, Disclaimer, Empty, Field, Gauge, Loading, fmtAppt, fmtDate, fmtDay, useLoad } from './ui.jsx';
import { PlanView } from './Patient.jsx';
import { ReportDetail } from './Reports.jsx';

export const doctorNav = [['patients', 'My patients', 'users'], ['appointments', 'Appointments', 'cal']];
const Head = ({ title, sub }) => <div className="page-head"><h1>{title}</h1>{sub && <p>{sub}</p>}</div>;

function Patients() {
  const s = useLoad(() => api('/doctor/patients'));
  return (
    <>
      <Head title="My patients" sub="Only patients assigned to you by an admin appear here." />
      {s.loading ? <Loading /> : s.error ? <Alert>{s.error}</Alert> : (
        <Card>{!s.data.patients.length ? <Empty>No patients assigned yet. An admin can assign patients to you.</Empty> : (
          <div className="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th /></tr></thead>
            <tbody>{s.data.patients.map((p) => <tr key={p.id}><td><b>{p.full_name}</b></td><td>{p.email}</td><td><Link className="btn sm" to={String(p.id)}>Open record</Link></td></tr>)}</tbody></table></div>
        )}</Card>
      )}
    </>
  );
}

function ApptActions({ a, onDone }) {
  const nav = useNavigate(); const [rep, setRep] = useState(false); const [summary, setSummary] = useState('');
  const mk = async () => { setErr(''); try { const r = await api(`/doctor/appointments/${a.id}/report`, { method: 'POST', body: { summary } }); nav(`/doctor/reports/${r.report.id}`); } catch (x) { if (x.data?.report_id) nav(`/doctor/reports/${x.data.report_id}`); else setErr(errMsg(x)); } };
  const [edit, setEdit] = useState(false); const [when, setWhen] = useState(a.scheduled_at.slice(0, 16)); const [err, setErr] = useState('');
  const put = async (body) => { setErr(''); try { await api(`/doctor/appointments/${a.id}`, { method: 'PUT', body }); setEdit(false); onDone(); } catch (x) { setErr(errMsg(x)); } };
  return (
    <div>
      <div className="row">
        {a.status !== 'completed' && <button className="btn sm" onClick={() => put({ status: 'completed' })}>Mark completed</button>}
        {a.status !== 'cancelled' && <button className="btn sm danger" onClick={() => put({ status: 'cancelled' })}>Cancel</button>}
        {a.status !== 'upcoming' && <button className="btn sm" onClick={() => put({ status: 'upcoming' })}>Reopen</button>}
        <button className="btn sm" onClick={() => setEdit(!edit)}>Reschedule</button>
        {a.status !== 'cancelled' && <button className="btn sm primary" onClick={() => setRep(!rep)}>Review report + QR</button>}
      </div>
      {rep && <div style={{ marginTop: 8, minWidth: 260 }}><textarea placeholder="Review summary for the patient (optional)" value={summary} onChange={(e) => setSummary(e.target.value)} /><button className="btn sm primary" style={{ marginTop: 6 }} onClick={mk}>Create report</button></div>}
      {edit && <div className="row" style={{ marginTop: 8 }}><input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} style={{ width: 'auto' }} /><button className="btn sm primary" onClick={() => put({ scheduled_at: when, status: 'upcoming' })}>Save</button></div>}
      {err && <small style={{ color: 'var(--red)' }}>{err}</small>}
    </div>
  );
}

function ApptList({ rows, onDone, showPatient }) {
  return !rows.length ? <Empty>No appointments yet.</Empty> : (
    <div className="table-wrap"><table>
      <thead><tr><th>When</th>{showPatient && <th>Patient</th>}<th>Reason</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>{rows.map((a) => <tr key={a.id}><td>{fmtAppt(a.scheduled_at)}</td>{showPatient && <td>{a.patient_name}</td>}<td>{a.reason}</td><td><Badge>{a.status}</Badge></td><td><ApptActions a={a} onDone={onDone} /></td></tr>)}</tbody>
    </table></div>
  );
}

function Appointments() {
  const s = useLoad(() => api('/doctor/appointments'));
  return (
    <>
      <Head title="Appointments" sub="Reschedule, complete or cancel visits with your patients." />
      {s.loading && !s.data ? <Loading /> : s.error ? <Alert>{s.error}</Alert> : <Card><ApptList rows={s.data.appointments} onDone={s.reload} showPatient /></Card>}
    </>
  );
}

function PostForm({ path, method = 'POST', fields, initial = {}, submit, onDone, extra }) {
  const [f, setF] = useState(initial); const [err, setErr] = useState(''); const [ok, setOk] = useState(''); const [busy, setBusy] = useState(false);
  async function go(e) {
    e.preventDefault(); setErr(''); setOk(''); setBusy(true);
    try { await api(path, { method, body: f }); setOk('Saved.'); if (!initial.title) setF({}); onDone(); } catch (x) { setErr(errMsg(x)); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={go}>
      <Alert>{err}</Alert><Alert kind="ok">{ok}</Alert>
      {fields.map(([k, label, type]) => (
        <Field key={k} label={label}>
          {type === 'text' ? <textarea value={f[k] ?? ''} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
            : <input type={type || 'text'} value={f[k] ?? ''} onChange={(e) => setF({ ...f, [k]: e.target.value })} />}
        </Field>
      ))}
      {extra && extra(f, setF)}
      <button className="btn primary" disabled={busy}>{busy ? 'Saving…' : submit}</button>
    </form>
  );
}

function PatientDetail() {
  const { pid } = useParams();
  const s = useLoad(() => api(`/doctor/patients/${pid}`), [pid]);
  const [tab, setTab] = useState('overview');
  const rp = useLoad(() => api(`/doctor/patients/${pid}/reports`), [pid]);
  if (s.loading && !s.data) return <Loading />;
  if (s.error) return <><Alert>{s.error}</Alert><Link className="btn" to="..">Back to patients</Link></>;
  const d = s.data; const last = d.predictions[0]; const plan = d.diet_plans.find((p) => p.status === 'active');
  const chart = d.measurements.map((m) => ({ d: new Date(m.recorded_at + 'Z').toLocaleDateString([], { month: 'short', day: 'numeric' }), glucose: m.glucose, bmi: m.bmi }));
  const tabs = [['overview', 'Overview'], ['activity', 'Activity'], ['plan', 'Diet plan'], ['notes', 'Notes'], ['appts', 'Appointments'], ['reports', 'Reports']];
  return (
    <>
      <Head title={d.patient.full_name} sub={d.patient.email} />
      <div className="pill-tabs" role="tablist">{tabs.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>

      {tab === 'overview' && <div className="grid g2">
        <Card title="Latest risk estimate">{last ? <><Gauge p={last.probability} level={last.risk_level} /><p className="muted" style={{ textAlign: 'center', margin: '10px 0' }}>{fmtDate(last.created_at)}</p><Disclaimer /></> : <Empty>The patient has not run a risk check.</Empty>}</Card>
        <Card title="Glucose and BMI over time">{chart.length < 2 ? <Empty>Needs at least two measurements.</Empty> : (
          <ResponsiveContainer width="100%" height={230}><LineChart data={chart} margin={{ left: -18, right: 8 }}><CartesianGrid stroke="#e8efed" vertical={false} /><XAxis dataKey="d" fontSize={12} tickLine={false} /><YAxis fontSize={12} tickLine={false} axisLine={false} /><Tooltip />
            <Line dataKey="glucose" stroke="#007f66" strokeWidth={3} /><Line dataKey="bmi" stroke="#d69e2e" strokeWidth={3} /></LineChart></ResponsiveContainer>)}</Card>
        <Card title="Medical history">
          <p><b>Family history:</b> {d.profile.family_history_diabetes ? 'Yes' : 'No'}</p>
          <p><b>History:</b> {d.profile.medical_history || '—'}</p><p><b>Medications:</b> {d.profile.medications || '—'}</p><p><b>Food preferences:</b> {d.profile.food_preferences || '—'}</p>
        </Card>
        <Card title="Prediction history">{!d.predictions.length ? <Empty>None yet.</Empty> : (
          <div className="table-wrap"><table><thead><tr><th>Date</th><th>Risk</th><th>Level</th></tr></thead><tbody>{d.predictions.map((p) => <tr key={p.id}><td>{fmtDate(p.created_at)}</td><td>{Math.round(p.probability * 100)}%</td><td><Badge>{p.risk_level}</Badge></td></tr>)}</tbody></table></div>)}</Card>
      </div>}

      {tab === 'activity' && <Card title="Food, activity and sleep">{!d.logs.length ? <Empty>No entries logged.</Empty> : (
        <div className="table-wrap"><table><thead><tr><th>Date</th><th>Steps</th><th>Exercise</th><th>Sleep</th><th>Meals</th></tr></thead>
          <tbody>{d.logs.map((l) => <tr key={l.id}><td>{fmtDay(l.log_date)}</td><td>{l.walking_steps ?? '—'}</td><td>{l.exercise_minutes ?? '—'}</td><td>{l.sleep_hours ?? '—'}</td><td>{l.meal_details || '—'}</td></tr>)}</tbody></table></div>)}</Card>}

      {tab === 'plan' && <div className="grid g2" style={{ alignItems: 'start' }}>
        <Card title={plan ? 'Update plan (saves a new version)' : 'Create diet plan'}>
          <PostForm key={plan?.id || 'new'} path={plan ? `/doctor/patients/${pid}/diet-plans/${plan.id}` : `/doctor/patients/${pid}/diet-plans`} method={plan ? 'PUT' : 'POST'}
            initial={plan ? { title: plan.title, meal_suggestions: plan.meal_suggestions, precautions: plan.precautions || '', lifestyle_recommendations: plan.lifestyle_recommendations || '' } : {}}
            fields={[['title', 'Title'], ['meal_suggestions', 'Meal suggestions', 'text'], ['precautions', 'Dietary precautions', 'text'], ['lifestyle_recommendations', 'Lifestyle recommendations', 'text']]}
            submit={plan ? 'Save new version' : 'Publish plan'} onDone={s.reload} />
        </Card>
        <Card title="Plans visible to patient">{!d.diet_plans.length ? <Empty>No plans yet.</Empty> : d.diet_plans.map((p) => <div key={p.id}><h3 style={{ fontSize: 15 }}>{p.title}</h3><PlanView p={p} /></div>)}</Card>
      </div>}

      {tab === 'notes' && <div className="grid g2" style={{ alignItems: 'start' }}>
        <Card title="Add note"><PostForm path={`/doctor/patients/${pid}/notes`} fields={[['note', 'Observation, progress or follow-up', 'text']]} submit="Save note" onDone={s.reload}
          extra={(f, setF) => (<><Field label="Type"><select value={f.note_type || 'observation'} onChange={(e) => setF({ ...f, note_type: e.target.value })}><option value="observation">Observation</option><option value="progress">Progress</option><option value="followup">Follow-up</option><option value="care_plan">Care plan</option></select></Field>
            <label className="check"><input type="checkbox" checked={!!f.visible_to_patient} onChange={(e) => setF({ ...f, visible_to_patient: e.target.checked })} />Share this note with the patient</label></>)} /></Card>
        <Card title="Previous notes">{!d.notes.length ? <Empty>No notes yet.</Empty> : d.notes.map((n) => <div className="plan-block" key={n.id}><h3>{fmtDate(n.created_at)} · {n.note_type.replace('_', ' ')} · {n.visible_to_patient ? 'shared with patient' : 'private'}</h3>{n.note}</div>)}</Card>
      </div>}

      {tab === 'reports' && <Card title="Review reports (QR + PDF)">{!rp.data?.reports.length ? <Empty>No reports yet. Open the Appointments tab and choose "Review report + QR" on a visit.</Empty> : (
        <div className="table-wrap"><table><thead><tr><th>Review date</th><th>Reason</th><th>Risk then</th><th /></tr></thead>
          <tbody>{rp.data.reports.map((r) => <tr key={r.id}><td>{fmtAppt(r.scheduled_at)}</td><td>{r.reason}</td><td>{r.risk_level ? <Badge>{r.risk_level}</Badge> : '—'}</td><td><Link className="btn sm" to={`/doctor/reports/${r.id}`}>Open</Link></td></tr>)}</tbody></table></div>)}</Card>}

      {tab === 'appts' && <div className="stack">
        <Card title="Schedule appointment"><PostForm path={`/doctor/patients/${pid}/appointments`} fields={[['scheduled_at', 'Date and time', 'datetime-local'], ['reason', 'Reason'], ['followup_instructions', 'Follow-up instructions', 'text']]} submit="Schedule" onDone={s.reload} /></Card>
        <Card title="Appointments"><ApptList rows={d.appointments} onDone={s.reload} /></Card>
      </div>}
    </>
  );
}

export const doctorPages = { patients: Patients, 'patients/:pid': PatientDetail, appointments: Appointments, 'reports/:rid': ReportDetail };