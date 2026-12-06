import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, downloadFile, errMsg } from './api.js';
import { Alert, Badge, Card, Disclaimer, Empty, Field, Gauge, Loading, fmtAppt, fmtDate, useLoad } from './ui.jsx';
import { Logo } from './Login.jsx';
import { useT } from './i18n.jsx';

const Head = ({ title, sub }) => { const t = useT(); return <div className="page-head"><h1>{t(title)}</h1>{sub && <p>{t(sub)}</p>}</div>; };
const Block = ({ title, children }) => children ? <div className="plan-block"><h3>{title}</h3>{children}</div> : null;

function SharePanel({ rid }) {
  const s = useLoad(() => api(`/patient/reports/${rid}/share`), [rid]);
  const [hours, setHours] = useState(24); const [link, setLink] = useState(null); const [err, setErr] = useState(''); const [copied, setCopied] = useState(false);
  const make = async () => { setErr(''); setCopied(false); try { setLink(await api(`/patient/reports/${rid}/share`, { method: 'POST', body: { hours } })); s.reload(); } catch (x) { setErr(errMsg(x)); } };
  const revoke = async () => { try { await api(`/patient/reports/${rid}/share`, { method: 'DELETE' }); setLink(null); s.reload(); } catch (x) { setErr(errMsg(x)); } };
  const n = s.data?.active_links.length || 0;
  return (
    <Card title="Temporary share link">
      <p className="muted" style={{ marginBottom: 12 }}>Anyone with the link can see a short summary (no contact details, no measurements) until it expires. You can revoke it any time.</p>
      <Alert>{err}</Alert>
      <Field label="Link lasts"><select value={hours} onChange={(e) => setHours(Number(e.target.value))}><option value={1}>1 hour</option><option value={24}>24 hours</option><option value={72}>3 days</option></select></Field>
      <div className="row"><button className="btn primary sm" onClick={make}>Create link</button>{n > 0 && <button className="btn danger sm" onClick={revoke}>Revoke all ({n})</button>}</div>
      {link && <div style={{ marginTop: 12 }}>
        <input readOnly value={link.url} onFocus={(e) => e.target.select()} aria-label="Share link" />
        <div className="row" style={{ marginTop: 8 }}><button className="btn sm" onClick={() => { navigator.clipboard?.writeText(link.url); setCopied(true); }}>{copied ? 'Copied' : 'Copy link'}</button><small className="muted">Expires {fmtDate(link.expires_at)}. Shown only once.</small></div>
      </div>}
    </Card>
  );
}

export function ReportView({ report, role }) {
  const t = useT();
  const s = report.snapshot; const a = s.appointment; const m = s.measurement; const [err, setErr] = useState('');
  const pdf = async () => { setErr(''); try { await downloadFile(`/reports/${report.id}/pdf`, `review-report-${report.id}.pdf`); } catch (x) { setErr(errMsg(x)); } };
  return (
    <div className="grid g-form" style={{ alignItems: 'start' }}>
      <div className="stack">
        <Card title="Review summary" action={<Badge kind="completed">Review {fmtAppt(a.scheduled_at)}</Badge>}>
          <p><b>Patient:</b> {s.patient.name} &nbsp;·&nbsp; <b>Doctor:</b> {s.doctor.name}</p>
          <p style={{ margin: '4px 0 12px' }}><b>Reason:</b> {a.reason}</p>
          <Block title="Doctor's review">{s.doctor_summary}</Block>
          <Block title="Follow-up instructions">{a.followup_instructions}</Block>
        </Card>
        <Card title="Risk estimate at this review">
          {s.prediction ? <><Gauge p={s.prediction.probability} level={s.prediction.risk_level} />
            <p className="muted" style={{ textAlign: 'center', margin: '8px 0 14px' }}>Calculated {fmtDate(s.prediction.created_at)}</p></> : <Empty>No risk estimate had been recorded.</Empty>}
          {m && <div className="table-wrap"><table><thead><tr><th>Glucose</th><th>BP</th><th>BMI</th><th>Insulin</th><th>Age</th></tr></thead>
            <tbody><tr>{['glucose', 'blood_pressure', 'bmi', 'insulin', 'age'].map((k) => <td key={k}>{m[k] ?? '—'}</td>)}</tr></tbody></table></div>}
          <div style={{ marginTop: 14 }}><Disclaimer /></div>
        </Card>
        {s.diet_plan && <Card title={`Diet plan: ${s.diet_plan.title} (v${s.diet_plan.version})`}>
          <Block title="Meal suggestions">{s.diet_plan.meal_suggestions}</Block><Block title="Precautions">{s.diet_plan.precautions}</Block><Block title="Lifestyle">{s.diet_plan.lifestyle_recommendations}</Block></Card>}
        {s.shared_notes.length > 0 && <Card title="Notes from your doctor">{s.shared_notes.map((n, i) => <Block key={i} title={fmtDate(n.created_at)}>{n.note}</Block>)}</Card>}
      </div>
      <div className="stack">
        <Card title="QR code">
          <img src={report.qr_png} alt="QR code that opens this report" style={{ width: '100%', maxWidth: 240, display: 'block', margin: '0 auto', imageRendering: 'pixelated' }} />
          <p className="muted" style={{ fontSize: 13, textAlign: 'center', margin: '10px 0' }}>Scanning opens this report. It contains no patient data, and you must sign in as the patient or their doctor.</p>
          <Alert>{err}</Alert>
          <button className="btn primary block" onClick={pdf}>{t('Download PDF')}</button>
        </Card>
        {role === 'patient' && <SharePanel rid={report.id} />}
      </div>
    </div>
  );
}

export function ReportDetail({ user }) {
  const { rid } = useParams(); const base = '/' + user.role;
  const s = useLoad(() => api(`/reports/${rid}`), [rid]);
  return (<><Head title="Review report" />
    {s.loading && !s.data ? <Loading /> : s.error ? <><Alert>{s.error}</Alert><Link className="btn" to={base}>Back</Link></> : <ReportView report={s.data.report} role={user.role} />}</>);
}

export function PatientReports() {
  const t = useT();
  const s = useLoad(() => api('/patient/reports'));
  return (<><Head title="Review reports" sub="A report is created each time your doctor completes a review. Each has a QR code and a PDF." />
    {s.loading ? <Loading /> : s.error ? <Alert>{s.error}</Alert> : (
      <Card>{!s.data.reports.length ? <Empty>No reports yet. They appear after a doctor completes a review.</Empty> : (
        <div className="table-wrap"><table><thead><tr><th>{t('Review date')}</th><th>{t('Reason')}</th><th>{t('Doctor')}</th><th>{t('Risk then')}</th><th /></tr></thead>
          <tbody>{s.data.reports.map((r) => <tr key={r.id}><td>{fmtAppt(r.scheduled_at)}</td><td>{r.reason}</td><td>{r.doctor_name}</td><td>{r.risk_level ? <Badge>{r.risk_level}</Badge> : '—'}</td>
            <td><Link className="btn sm" to={String(r.id)}>{t('Open')}</Link></td></tr>)}</tbody></table></div>)}</Card>)}</>);
}

// Opened by scanning a QR code. Login is required (App.jsx shows the login page first), then access is checked by the server.
export function ScanPage({ user }) {
  const { publicId } = useParams();
  const s = useLoad(() => api(`/reports/scan/${encodeURIComponent(publicId)}`), [publicId]);
  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '24px 20px 60px' }}>
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 20 }}>
        <div className="brand"><Logo /> GlucoGuard</div><Link className="btn sm" to={'/' + user.role}>Go to my dashboard</Link></div>
      <Head title="Review report" />
      {s.loading ? <Loading /> : s.error ? <Card><Alert>{s.status === 404 || true ? 'This report was not found, or your account is not allowed to view it.' : s.error}</Alert>
        <p className="muted">Only the patient and their assigned doctor can open a report. Try signing in with the right account.</p></Card>
        : <ReportView report={s.data.report} role={user.role} />}
    </div>
  );
}

// Public page for temporary share links. No login; limited summary only.
export function SharedPage() {
  const { token } = useParams();
  const s = useLoad(() => api(`/shared/${encodeURIComponent(token)}`), [token]);
  const d = s.data?.summary;
  return (
    <div style={{ maxWidth: 560, margin: '0 auto', padding: '32px 20px' }}>
      <div className="brand" style={{ marginBottom: 20 }}><Logo /> GlucoGuard</div>
      {s.loading ? <Loading /> : s.error || !d ? <Card><Alert>This link is invalid, expired or was revoked.</Alert></Card> : (
        <Card title={`Review summary for ${d.patient_first_name}`}>
          <p className="muted" style={{ marginBottom: 12 }}>Shared by the patient · link expires {fmtDate(d.link_expires_at)}</p>
          {d.probability != null && <Gauge p={d.probability} level={d.risk_level} />}
          <p style={{ margin: '14px 0 4px' }}><b>Doctor:</b> {d.doctor_name}</p>
          <p><b>Review date:</b> {fmtDate(d.review_date)}</p>
          {d.plan_title && <p><b>Diet plan:</b> {d.plan_title}</p>}
          <Block title="Follow-up instructions">{d.followup_instructions}</Block>
          <Disclaimer />
        </Card>)}
    </div>
  );
}