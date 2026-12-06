import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useI18n } from './i18n.jsx';
import { HELP_RE, READ_RE, STOP_RE, parseFields, parseNav } from './voiceLogic.js';

// Lets the Risk check page register a function that fills its form fields.
const Ctx = createContext({ register: () => () => {}, hasHandler: () => false, fill: () => {} });
export function VoiceProvider({ children }) {
  const ref = useRef(null);
  const api = useMemo(() => ({
    register(fn) { ref.current = fn; return () => { if (ref.current === fn) ref.current = null; }; },
    hasHandler: () => !!ref.current,
    fill: (k, v) => ref.current?.(k, v),
  }), []);
  return <Ctx.Provider value={api}>{children}</Ctx.Provider>;
}
export const useVoice = () => useContext(Ctx);

const REC_LANG = { en: 'en-IN', hi: 'hi-IN', kn: 'kn-IN' };
const FIELD_LABEL = { glucose: 'Glucose', bmi: 'BMI', age: 'Age', pregnancies: 'Pregnancies', blood_pressure: 'Blood pressure',
  insulin: 'Insulin', skin_thickness: 'Skin-fold thickness', diabetes_pedigree: 'Family-history score' };
const HELP = 'Try: “open appointments”, “glucose 120 and age 50”, “read this page”. I only open pages, fill the risk form and read pages aloud. I do not give medical advice.';

export function VoiceAssistant({ nav, base }) {
  const { t, lang } = useI18n();
  const go = useNavigate();
  const voice = useVoice();
  const [open, setOpen] = useState(false);
  const [listening, setListening] = useState(false);
  const [heard, setHeard] = useState('');
  const [msg, setMsg] = useState('');
  const [typed, setTyped] = useState('');
  const [asked, setAsked] = useState(false);
  const [ok, setOk] = useState(() => { try { return localStorage.getItem('voice_ok') === '1'; } catch { return false; } });
  const recRef = useRef(null);
  const navKeys = nav.map((n) => n[0]);
  const Rec = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition);

  const speak = useCallback((text) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = REC_LANG[lang];
    const v = window.speechSynthesis.getVoices().find((x) => x.lang.toLowerCase().startsWith(lang));
    if (v) u.voice = v;
    window.speechSynthesis.speak(u);
  }, [lang]);
  const say = (text) => { setMsg(text); speak(text); };

  function run(raw) {
    const text = raw.trim();
    if (!text) return;
    setHeard(text);
    const lower = text.toLowerCase();
    if (STOP_RE.test(lower)) { window.speechSynthesis?.cancel(); setMsg(''); return; }
    if (READ_RE.test(lower)) {                       // reads whatever is on the page (e.g. a result or the diet plan)
      const el = document.querySelector('main.main');
      setMsg(t('Reading the page'));
      speak((el?.innerText || '').slice(0, 1800));
      return;
    }
    const fields = parseFields(lower);
    if (fields.length) {
      if (!voice.hasHandler()) return say(t('Open the Risk check page first to fill the form by voice.'));
      fields.forEach(([k, v]) => voice.fill(k, v));   // fills the form only; the person reviews and submits it
      return say(fields.map(([k, v]) => `${t(FIELD_LABEL[k])} ${t('set to')} ${v}`).join(', '));
    }
    const target = parseNav(lower, navKeys);
    if (target) {
      const label = nav.find((n) => n[0] === target)[1];
      go(`${base}/${target}`);
      return say(`${t('Opening')} ${t(label)}`);
    }
    if (HELP_RE.test(lower)) return say(t(HELP));
    say(t('Sorry, I did not understand. I can open pages, fill the risk form and read pages aloud.'));
  }

  function stopListening() { try { recRef.current?.stop(); } catch { /* already stopped */ } setListening(false); }
  function listen() {
    if (!Rec) { setMsg(t('Voice input works in Chrome or Edge. You can still type commands.')); return; }
    if (!ok) { setAsked(true); return; }
    window.speechSynthesis?.cancel();
    const r = new Rec();
    r.lang = REC_LANG[lang]; r.interimResults = false; r.maxAlternatives = 1;
    r.onresult = (e) => run(e.results[0][0].transcript);
    r.onend = () => setListening(false);
    r.onerror = (e) => { setListening(false); setMsg(e.error === 'not-allowed' ? t('Microphone permission was denied.') : t('Could not hear you. Try again or type.')); };
    recRef.current = r; setListening(true); r.start();
  }
  const accept = () => { try { localStorage.setItem('voice_ok', '1'); } catch { /* ignore */ } setOk(true); setAsked(false); setTimeout(listen, 0); };

  useEffect(() => () => { try { recRef.current?.stop(); } catch { /* ignore */ } window.speechSynthesis?.cancel(); }, []);
  useEffect(() => { if (!open) { stopListening(); window.speechSynthesis?.cancel(); } }, [open]);

  return (
    <>
      <button className="voice-fab" onClick={() => setOpen(!open)} aria-label={t('Voice assistant')} aria-expanded={open}>
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
      </button>
      {open && (
        <section className="voice-panel card" role="dialog" aria-label={t('Voice assistant')}>
          <header className="card-head"><h2>{t('Voice assistant')}</h2><button className="btn sm" onClick={() => setOpen(false)} aria-label="Close">✕</button></header>
          {asked && !ok ? (
            <>
              <p className="muted" style={{ marginBottom: 12 }}>{t("Privacy notice: in Chrome, voice recognition sends your audio to Google's servers to turn it into text. Nothing is saved by this app.")}</p>
              <button className="btn primary block" onClick={accept}>{t('I understand, continue')}</button>
            </>
          ) : (
            <>
              <button className={'mic-btn' + (listening ? ' on' : '')} onClick={listening ? stopListening : listen}>
                {listening ? t('Listening…') : t('Tap the mic and speak')}
              </button>
              <form onSubmit={(e) => { e.preventDefault(); run(typed); setTyped(''); }} className="row" style={{ marginTop: 10, flexWrap: 'nowrap' }}>
                <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t('Speak or type a command')} aria-label={t('Speak or type a command')} />
                <button className="btn sm">{t('Send')}</button>
              </form>
              {heard && <p className="muted" style={{ marginTop: 10 }}>“{heard}”</p>}
              {msg && <p className="voice-msg" aria-live="polite">{msg}</p>}
              <div className="row" style={{ marginTop: 10 }}>
                <button className="btn sm" onClick={() => run('read')}>{t('Read this page aloud')}</button>
                <button className="btn sm" onClick={() => { window.speechSynthesis?.cancel(); setMsg(''); }}>{t('Stop')}</button>
              </div>
              <p className="muted" style={{ fontSize: 12.5, marginTop: 10 }}>{t(HELP)}</p>
            </>
          )}
        </section>
      )}
    </>
  );
}
