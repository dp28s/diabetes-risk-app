import { useState } from 'react';
import { api, errMsg } from './api.js';
import { Alert, Badge, Card, Empty, Field, Loading, Stat, fmtDate, useLoad } from './ui.jsx';

export const adminNav = [['overview', 'Overview', 'home'], ['users', 'Users', 'users'], ['assignments', 'Assignments', 'link'], ['audit', 'Audit log', 'log'], ['system', 'System', 'shield']];
const Head = ({ title, sub }) => <div className="page-head"><h1>{title}</h1>{sub && <p>{sub}</p>}</div>;
const Wait = ({ s, children }) => (s.loading && !s.data ? <Loading /> : s.error ? <Alert>{s.error}</Alert> : children);

function Overview() {
  const s = useLoad(() => api('/admin/stats'));
  const d = s.data;
  return (<><Head title="System overview" sub="Counts only. Clinical records are not visible to admins." />
    <Wait s={s}>{d && <div className="grid g4">
      <Stat label="Patients" value={d.total_patients} /><Stat label="Doctors" value={d.total_doctors} />
      <Stat label="Pending approvals" value={d.pending_accounts} /><Stat label="Risk assessments" value={d.total_risk_assessments} />
      <Stat label="Appointments" value={d.total_appointments} /><Stat label="Upcoming" value={d.upcoming_appointments} />
      <Stat label="Completed" value={d.completed_appointments} /><Stat label="Audit events" value={d.audit_events} />
    </div>}</Wait></>);
}

function Users({ user }) {
  const [role, setRole] = useState(''); const [status, setStatus] = useState(''); const [err, setErr] = useState('');
  const s = useLoad(() => api(`/admin/users?role=${role}&status=${status}`), [role, status]);
  const set = async (id, st) => { setErr(''); try { await api(`/admin/users/${id}/status`, { method: 'PUT', body: { status: st } }); s.reload(); } catch (x) { setErr(errMsg(x)); } };
  return (<><Head title="Users" sub="Approve, suspend or deactivate accounts." />
    <Card action={<div className="row">
      <select value={role} onChange={(e) => setRole(e.target.value)} style={{ width: 'auto' }}><option value="">All roles</option><option value="patient">Patients</option><option value="doctor">Doctors</option><option value="admin">Admins</option></select>
      <select value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: 'auto' }}><option value="">All statuses</option><option value="pending">Pending</option><option value="active">Active</option><option value="suspended">Suspended</option><option value="deactivated">Deactivated</option></select></div>}>
      <Alert>{err}</Alert>
      <Wait s={s}>{!s.data?.users.length ? <Empty>No users match.</Empty> : <div className="table-wrap"><table>
        <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Last login</th><th>Actions</th></tr></thead>
        <tbody>{s.data.users.map((u) => <tr key={u.id}><td><b>{u.full_name}</b></td><td>{u.email}</td><td style={{ textTransform: 'capitalize' }}>{u.role}</td><td><Badge>{u.status}</Badge></td><td>{fmtDate(u.last_login_at)}</td>
          <td>{u.id === user.id ? <span className="muted">You</span> : <div className="row">
            {u.status === 'pending' && <button className="btn sm primary" onClick={() => set(u.id, 'active')}>Approve</button>}
            {['suspended', 'deactivated'].includes(u.status) && <button className="btn sm" onClick={() => set(u.id, 'active')}>Activate</button>}
            {u.status === 'active' && <><button className="btn sm" onClick={() => set(u.id, 'suspended')}>Suspend</button><button className="btn sm danger" onClick={() => set(u.id, 'deactivated')}>Deactivate</button></>}
          </div>}</td></tr>)}</tbody></table></div>}</Wait>
    </Card></>);
}

function Assignments() {
  const users = useLoad(() => api('/admin/users'));
  const list = useLoad(() => api('/admin/assignments'));
  const [f, setF] = useState({ patient_id: '', doctor_id: '' }); const [err, setErr] = useState(''); const [ok, setOk] = useState('');
  const pts = users.data?.users.filter((u) => u.role === 'patient' && u.status === 'active') || [];
  const docs = users.data?.users.filter((u) => u.role === 'doctor' && u.status === 'active') || [];
  async function go(e) {
    e.preventDefault(); setErr(''); setOk('');
    try { await api('/admin/assignments', { method: 'POST', body: f }); setOk('Assignment saved. Any earlier doctor lost access to this patient.'); list.reload(); } catch (x) { setErr(errMsg(x)); }
  }
  return (<><Head title="Doctor–patient assignments" sub="A patient has one active doctor. Reassigning moves access immediately." />
    <div className="stack">
      <Card title="Assign or reassign"><form onSubmit={go}><Alert>{err}</Alert><Alert kind="ok">{ok}</Alert>
        <div className="form-grid">
          <Field label="Patient"><select required value={f.patient_id} onChange={(e) => setF({ ...f, patient_id: e.target.value })}><option value="">Choose patient</option>{pts.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></Field>
          <Field label="Doctor"><select required value={f.doctor_id} onChange={(e) => setF({ ...f, doctor_id: e.target.value })}><option value="">Choose doctor</option>{docs.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></Field>
        </div><button className="btn primary">Save assignment</button></form></Card>
      <Card title="Current assignments"><Wait s={list}>{!list.data?.assignments.length ? <Empty>No assignments yet.</Empty> : <div className="table-wrap"><table>
        <thead><tr><th>Patient</th><th>Doctor</th><th>Since</th></tr></thead>
        <tbody>{list.data.assignments.map((a) => <tr key={a.id}><td>{a.patient_name}</td><td>{a.doctor_name}</td><td>{fmtDate(a.assigned_at)}</td></tr>)}</tbody></table></div>}</Wait></Card>
    </div></>);
}

function Audit() {
  const s = useLoad(() => api('/admin/audit-logs?limit=200'));
  return (<><Head title="Audit log" sub="Security events and important actions, newest first." />
    <Card><Wait s={s}>{!s.data?.logs.length ? <Empty>No events yet.</Empty> : <div className="table-wrap"><table>
      <thead><tr><th>Time</th><th>Action</th><th>User ID</th><th>Target</th><th>IP</th></tr></thead>
      <tbody>{s.data.logs.map((l) => <tr key={l.id}><td>{fmtDate(l.created_at)}</td><td>{l.action.replace(/_/g, ' ')}</td><td>{l.actor_user_id ?? '—'}</td><td>{l.entity_type ? `${l.entity_type} #${l.entity_id ?? ''}` : '—'}</td><td>{l.ip_address || '—'}</td></tr>)}</tbody></table></div>}</Wait></Card></>);
}

function System() {
  const st = useLoad(() => api('/admin/system-status'));
  const md = useLoad(() => api('/admin/models'));
  const [err, setErr] = useState('');
  const act = async (id) => { setErr(''); try { await api(`/admin/models/${id}/activate`, { method: 'PUT' }); md.reload(); } catch (x) { setErr(errMsg(x)); } };
  const ok = (v) => <Badge kind={['ok', 'loaded'].includes(v) ? 'active' : 'high'}>{v}</Badge>;
  return (<><Head title="System" sub="Service health and machine-learning model versions." />
    <div className="stack">
      <Card title="Status"><Wait s={st}>{st.data && <div className="row" style={{ gap: 24 }}><span>Backend {ok(st.data.backend)}</span><span>Database {ok(st.data.database)}</span><span>Model {ok(st.data.model)}</span></div>}</Wait></Card>
      <Card title="Model versions"><Alert>{err}</Alert><Wait s={md}>{!md.data?.models.length ? <Empty>No model registered. Train one with python ml/train_model.py.</Empty> : <div className="table-wrap"><table>
        <thead><tr><th>Version</th><th>Algorithm</th><th>Test F1</th><th>Created</th><th>Status</th><th /></tr></thead>
        <tbody>{md.data.models.map((m) => <tr key={m.id}><td>{m.version_label}</td><td>{m.algorithm}</td>
          <td>{m.metrics_json?.test_metrics?.[m.algorithm]?.f1?.toFixed(2) ?? '—'}</td><td>{fmtDate(m.created_at)}</td><td><Badge>{m.is_active ? 'active' : 'inactive'}</Badge></td>
          <td>{!m.is_active && <button className="btn sm" onClick={() => act(m.id)}>Activate</button>}</td></tr>)}</tbody></table></div>}</Wait></Card>
    </div></>);
}

export const adminPages = { overview: Overview, users: Users, assignments: Assignments, audit: Audit, system: System };
