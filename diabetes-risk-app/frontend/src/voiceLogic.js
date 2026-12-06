// Pure helpers for the voice assistant (no browser APIs), so they can be unit-tested with plain Node.
export const normalizeDigits = (s) => s.replace(/[०-९೦-೯]/g, (c) => {
  const i = '०१२३४५६७८९'.indexOf(c);
  return i >= 0 ? i : '೦೧೨೩೪೫೬೭೮೯'.indexOf(c);
});

const UNITS = { zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, thirteen: 13,
  fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19 };
const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };

// English number words only ("one hundred twenty", "thirty three point six"). Hindi/Kannada rely on digits.
export function wordsToNumber(text) {
  const tokens = text.toLowerCase().replace(/[^a-z0-9\s-]/g, ' ').replace(/-/g, ' ').split(/\s+/).filter(Boolean);
  let cur = 0, found = false, inDec = false, dec = '';
  for (const tok of tokens) {
    if (inDec) { if (tok in UNITS && UNITS[tok] < 10) dec += UNITS[tok]; else break; continue; }
    if (tok === 'point' || tok === 'dot') { if (!found) break; inDec = true; continue; }
    if (tok in UNITS) { cur += UNITS[tok]; found = true; }
    else if (tok in TENS) { cur += TENS[tok]; found = true; }
    else if (tok === 'hundred') { cur = (cur || 1) * 100; found = true; }
    else if (tok === 'and' || tok === 'a') continue;
    else if (found) break;
  }
  return found ? Number(cur + (dec ? '.' + dec : '')) : null;
}

export function findNumber(segment) {
  const s = normalizeDigits(segment);
  const m = s.match(/\d+(?:[.,]\d+)?/);
  return m ? Number(m[0].replace(',', '.')) : wordsToNumber(s);
}

export const FIELD_PATTERNS = [
  ['glucose', /glucose|sugar|ग्लूकोज|शुगर|चीनी|ಗ್ಲೂಕೋಸ್|ಸಕ್ಕರೆ|ಶುಗರ್/g],
  ['bmi', /bmi|बीएमआई|ಬಿಎಂಐ/g],
  ['age', /\bage\b|उम्र|आयु|ವಯಸ್ಸು|ವಯಸು/g],
  ['pregnancies', /pregnan|गर्भ|प्रेग्नेंसी|ಗರ್ಭ|ಪ್ರೆಗ್ನೆನ್ಸಿ/g],
  ['blood_pressure', /pressure|\bbp\b|ब्लड प्रेशर|प्रेशर|रक्तचाप|ರಕ್ತದೊತ್ತಡ|ಬಿಪಿ/g],
  ['insulin', /insulin|इंसुलिन|ಇನ್ಸುಲಿನ್/g],
  ['skin_thickness', /skin|त्वचा|ಚರ್ಮ/g],
  ['diabetes_pedigree', /family|pedigree|परिवार|ಕುಟುಂಬ/g],
];

// "glucose 120 and age fifty" -> [['glucose',120],['age',50]]
export function parseFields(text) {
  const lower = text.toLowerCase();
  const hits = [];
  for (const [key, re] of FIELD_PATTERNS) {
    for (const m of lower.matchAll(new RegExp(re.source, 'g'))) hits.push({ key, start: m.index, end: m.index + m[0].length });
  }
  hits.sort((a, b) => a.start - b.start);
  const out = [];
  hits.forEach((h, i) => {
    if (i + 1 < hits.length && hits[i + 1].start < h.end) return;   // overlapping alias
    const next = hits.slice(i + 1).find((x) => x.start >= h.end);
    const n = findNumber(lower.slice(h.end, next ? next.start : undefined));
    if (n != null && !out.some(([k]) => k === h.key)) out.push([h.key, n]);
  });
  return out;
}

export const NAV_PATTERNS = [
  ['risk-check', /risk|check|जोखिम|जांच|जाँच|ಅಪಾಯ|ತಪಾಸಣೆ/], ['history', /history|इतिहास|ಇತಿಹಾಸ/],
  ['daily-log', /daily|\blog\b|दैनिक|लॉग|ದೈನಂದಿನ|ದಾಖಲೆ|ಲಾಗ್/], ['diet-plan', /diet|आहार|डाइट|ಆಹಾರ|ಡಯಟ್/],
  ['appointments', /appointment|अपॉइंटमेंट|अपॉइन्टमेंट|नियुक्ति|ಅಪಾಯಿಂಟ್|ನೇಮಕ/], ['reports', /report|रिपोर्ट|ವರದಿ/],
  ['profile', /profile|प्रोफाइल|प्रोफ़ाइल|ಪ್ರೊಫೈಲ್/], ['patients', /patient|मरीज|रोगी|ರೋಗಿ/],
  ['users', /\busers?\b|उपयोगकर्ता|ಬಳಕೆದಾರ/], ['assignments', /assign|असाइन|ನಿಯೋಜ/], ['audit', /audit|ऑडिट|ಆಡಿಟ್/],
  ['system', /system|सिस्टम|ಸಿಸ್ಟಮ್/], ['overview', /overview|home|dashboard|ओवरव्यू|होम|डैशबोर्ड|सारांश|ಮುಖಪುಟ|ಅವಲೋಕನ|ಡ್ಯಾಶ್/],
];

export function parseNav(text, available) {
  const lower = text.toLowerCase();
  const hit = NAV_PATTERNS.find(([key, re]) => available.includes(key) && re.test(lower));
  return hit ? hit[0] : null;
}

export const STOP_RE = /\bstop\b|रुको|रुकिए|बंद करो|ನಿಲ್ಲಿಸು/;
export const READ_RE = /\bread\b|पढ़|पढ|ಓದು/;
export const HELP_RE = /help|मदद|सहायता|ಸಹಾಯ/;
