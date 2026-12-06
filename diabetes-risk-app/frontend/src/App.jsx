import { useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { api, getToken, setToken } from './api.js';
import { Loading } from './ui.jsx';
import { useI18n } from './i18n.jsx';
import Login from './Login.jsx';
import Shell from './Shell.jsx';
import { patientNav, patientPages } from './Patient.jsx';
import { doctorNav, doctorPages } from './Doctor.jsx';
import { ScanPage, SharedPage } from './Reports.jsx';
import { adminNav, adminPages } from './Admin.jsx';

const ROLES = {
  patient: { base: '/patient', nav: patientNav, pages: patientPages },
  doctor: { base: '/doctor', nav: doctorNav, pages: doctorPages },
  admin: { base: '/admin', nav: adminNav, pages: adminPages },
};

export default function App() {
  const [user, setUser] = useState(null);
  const { setLang } = useI18n();
  const [ready, setReady] = useState(!getToken());

  useEffect(() => {
    if (!getToken()) return;
    api('/auth/me').then((r) => setUser(r.user)).catch(() => setToken(null)).finally(() => setReady(true));
  }, []);

  useEffect(() => { if (user?.preferred_language) setLang(user.preferred_language); }, [user?.id]); // eslint-disable-line

  const logout = () => { setToken(null); setUser(null); };
  if (!ready) return <Loading />;
  // Public share links work without login; everything else needs a session (the URL is kept, so a scanned QR
  // code shows the login page first and then opens the report).
  if (!user) return <Routes><Route path="/shared/:token" element={<SharedPage />} /><Route path="*" element={<Login onLogin={setUser} />} /></Routes>;

  const r = ROLES[user.role];
  return (
    <Routes>
      <Route path="/shared/:token" element={<SharedPage />} />
      {user.role !== 'admin' && <Route path="/report/:publicId" element={<ScanPage user={user} />} />}
      {/* Each role only gets its own route tree. The backend enforces permissions again on every request. */}
      <Route path={r.base + '/*'} element={<Shell user={user} nav={r.nav} pages={r.pages} base={r.base} onLogout={logout} />} />
      <Route path="*" element={<Navigate to={`${r.base}/${r.nav[0][0]}`} replace />} />
    </Routes>
  );
}
