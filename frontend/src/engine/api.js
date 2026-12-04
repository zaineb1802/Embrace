// Single AI mode: every reply and story comes from the Embrace server (Gemini).
// The app calls /api/* on its own origin; Vite forwards that to the backend
// (see vite.config.js). Set VITE_API_BASE only if the backend lives elsewhere.
// Safety is checked on the device first, so a trusted-adult message never waits
// for the network.
import { safetyReply, adultCardText } from './engine.js';

const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '');

export class ServerError extends Error {}

async function call(path, body, timeoutMs = 75000) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetch(BASE + path, {
      method: body ? 'POST' : 'GET',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: ctrl.signal,
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new ServerError(data.detail || (r.status >= 500 ? 'Cannot reach the Embrace server. Is it running on port 8000?' : `Server error ${r.status}`));
    return data;
  } catch (e) {
    if (e instanceof ServerError) throw e;
    throw new ServerError(e.name === 'AbortError' ? 'The server took too long to answer.' : 'Cannot reach the Embrace server.');
  } finally {
    clearTimeout(t);
  }
}

/** Is the backend running? Resolves to { ok, model } or { ok: false, error }. */
export async function checkServer() {
  try {
    return await call('/api/health', null, 5000);
  } catch (e) {
    return { ok: false, error: e.message };
  }
}

export async function getResponse(input) {
  const local = safetyReply(input);
  if (local) return local;
  const r = await call('/api/respond', input);
  if (r.safety?.level && r.safety.level !== 'none' && !r.adultCard) r.adultCard = adultCardText(input.lang);
  return r;
}

export async function getStory(input) {
  return call('/api/story', input);
}
