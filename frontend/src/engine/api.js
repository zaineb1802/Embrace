// Optional server mode. If VITE_API_BASE is empty or the server is unreachable,
// Embrace falls back to the on-device engine so the demo always works offline.
import kb from '../../../shared/knowledge-base.json';
import { respond as localRespond, generateStory as localStory } from './engine.js';

const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '');

async function post(path, body) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 6000);
  try {
    const r = await fetch(BASE + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return await r.json();
  } finally {
    clearTimeout(t);
  }
}

export const serverConfigured = Boolean(BASE);

export async function getResponse(input) {
  const local = localRespond(kb, input);
  // Safety escalations are always decided on-device first and never wait for the network.
  if (!BASE || local.safety.level !== 'none') return local;
  try {
    return await post('/api/respond', input);
  } catch {
    return local;
  }
}

export async function getStory(input) {
  if (!BASE) return localStory(input);
  try {
    return await post('/api/story', input);
  } catch {
    return localStory(input);
  }
}
