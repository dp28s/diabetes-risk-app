// Token lives in sessionStorage (cleared when the tab closes). All calls go through /api (Vite proxy -> Flask).
const KEY = 'drp_token';
export const getToken = () => sessionStorage.getItem(KEY);
export const setToken = (t) => (t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY));

export async function api(path, { method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  const t = getToken();
  if (t) headers.Authorization = 'Bearer ' + t;
  let res;
  try {
    res = await fetch('/api' + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw { status: 0, data: { error: 'network' } };
  }
  let data = {};
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) throw { status: res.status, data };
  return data;
}

const MESSAGES = {
  network: 'Cannot reach the server. Make sure the Flask backend is running on port 5000.',
  invalid_credentials: 'Email or password is incorrect.',
  account_locked: 'Too many failed attempts. Ask an admin to unlock your account.',
  account_pending: 'Your account is waiting for admin approval.',
  account_suspended: 'This account has been suspended. Contact an admin.',
  account_deactivated: 'This account is deactivated. Contact an admin.',
  account_inactive: 'This account is not active.',
  unauthorized: 'Please sign in again.',
  token_expired: 'Your session expired. Please sign in again.',
  forbidden: 'You do not have permission to do that.',
  not_found: 'That record was not found.',
  model_unavailable: 'The prediction model is not trained yet. Run python ml/train_model.py.',
};

export function errMsg(e) {
  const d = e?.data || {};
  if (d.fields) return Object.entries(d.fields).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${v}`).join(' · ');
  return d.message || MESSAGES[d.error] || 'Something went wrong. Please try again.';
}

// Authenticated file download (a plain <a href> cannot send the Authorization header).
export async function downloadFile(path, filename) {
  const res = await fetch('/api' + path, { headers: { Authorization: 'Bearer ' + getToken() } });
  if (!res.ok) throw { status: res.status, data: {} };
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
