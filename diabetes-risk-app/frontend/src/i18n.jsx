import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import hi from './locales/hi.js';
import kn from './locales/kn.js';

export const LANGS = [['en', 'English'], ['hi', 'हिन्दी'], ['kn', 'ಕನ್ನಡ']];
const DICT = { hi, kn };
const Ctx = createContext({ lang: 'en', setLang() {}, t: (s) => s });

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    try { const l = localStorage.getItem('lang'); return LANGS.some((x) => x[0] === l) ? l : 'en'; } catch { return 'en'; }
  });
  const setLang = useCallback((l) => {
    if (!LANGS.some((x) => x[0] === l)) return;
    setLangState(l);
    try { localStorage.setItem('lang', l); } catch { /* storage unavailable */ }
  }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  // English text is the key. Anything without a translation (including doctor-written content) is shown unchanged.
  const t = useCallback((s) => (typeof s === 'string' && DICT[lang]?.[s]) || s, [lang]);
  const value = useMemo(() => ({ lang, setLang, t }), [lang, setLang, t]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
export const useT = () => useContext(Ctx).t;
