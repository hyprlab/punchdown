/* What was typed in a form and not saved, kept in this browser until it is
 * saved or discarded. Never a password: forms.js leaves those out. */
const PREFIX = "draft:";
const KEEP = 30 * 24 * 3600 * 1000;

export function keepDraft(key, data) {
  try { localStorage.setItem(PREFIX + key, JSON.stringify({ at: Date.now(), data })); } catch { /* full, or private browsing */ }
}

export function readDraft(key) {
  try { return JSON.parse(localStorage.getItem(PREFIX + key))?.data || null; } catch { return null; }
}

export function clearDraft(key) {
  try { localStorage.removeItem(PREFIX + key); } catch { /* as above */ }
}

// One nobody came back for in a month is gone.
try {
  for (const key of Object.keys(localStorage).filter((name) => name.startsWith(PREFIX))) {
    if (!(Date.now() - JSON.parse(localStorage.getItem(key)).at < KEEP)) localStorage.removeItem(key);
  }
} catch { /* as above */ }
