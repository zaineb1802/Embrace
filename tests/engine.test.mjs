// Tests for the on-device safety layer. Run: cd mvp/frontend && npm test
// (Replies and stories come from the AI server; see mvp/backend/test_app.py.)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { detectSafety, safetyReply, STORY_IDS } from '../frontend/src/engine/engine.js';

test('bullying picture choice triggers a trusted-adult message (EN)', () => {
  const r = safetyReply({ chips: ['Someone was unkind to me'], lang: 'en' });
  assert.equal(r.safety.level, 'concern');
  assert.match(r.message, /trusted adult/i);
  assert.ok(r.adultCard);
});

test('danger triggers urgent escalation (EN + AR)', () => {
  assert.equal(detectSafety('a boy hit me at school').level, 'urgent');
  assert.equal(detectSafety('ولد ضربني في المدرسة').level, 'urgent');
  const r = safetyReply({ text: 'he hit me', lang: 'ar' });
  assert.equal(r.safety.level, 'urgent');
  assert.match(r.message, /شخص كبير/);
});

test('benign text is not escalated and goes to the AI', () => {
  assert.equal(detectSafety('I played football and it was fun').level, 'none');
  assert.equal(safetyReply({ text: 'I lost my toy', lang: 'en' }), null);
});

test('story scenarios are listed', () => {
  assert.deepEqual(STORY_IDS, ['join-game', 'loud-lunch', 'plans-change']);
});
