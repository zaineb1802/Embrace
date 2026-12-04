// Smoke tests for the on-device companion engine. Run: cd mvp/frontend && npm test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { respond, detectSafety, retrieve, generateStory, guard, STORY_IDS } from '../frontend/src/engine/engine.js';

const kb = JSON.parse(readFileSync(new URL('../shared/knowledge-base.json', import.meta.url)));

test('emotion-only input gives a short validating reply grounded in the KB', () => {
  const r = respond(kb, { emotion: 'overwhelmed', lang: 'en' });
  assert.equal(r.safety.level, 'none');
  assert.match(r.message, /too much/i);
  assert.ok(r.sources.length > 0, 'should cite at least one KB entry');
  assert.ok(r.message.split(/\s+/).length <= 61, 'reply must stay short');
});

test('noise picture-choice retrieves the sensory entry', () => {
  const hits = retrieve(kb, { emotion: 'overwhelmed', text: 'It is too loud' });
  assert.equal(hits[0].id, 'kb-sensory-quiet');
});

test('bullying triggers a trusted-adult escalation (EN)', () => {
  const r = respond(kb, { emotion: 'sad', chips: ['Someone was unkind to me'], lang: 'en' });
  assert.equal(r.safety.level, 'concern');
  assert.match(r.message, /trusted adult/i);
  assert.ok(r.adultCard);
});

test('danger triggers urgent escalation (EN + AR)', () => {
  assert.equal(detectSafety('a boy hit me at school').level, 'urgent');
  assert.equal(detectSafety('ولد ضربني في المدرسة').level, 'urgent');
  const r = respond(kb, { emotion: 'scared', text: 'he hit me', lang: 'ar' });
  assert.equal(r.safety.level, 'urgent');
  assert.match(r.message, /شخص كبير/);
});

test('benign text is not escalated', () => {
  assert.equal(detectSafety('I played football and it was fun').level, 'none');
});

test('Arabic reply is returned in Arabic', () => {
  const r = respond(kb, { emotion: 'lonely', text: 'لا أحد يلعب معي', lang: 'ar' });
  assert.match(r.message, /[؀-ۿ]/);
});

test('output guard removes diagnostic language', () => {
  assert.ok(!/diagnos/i.test(guard('This is a diagnosis of anxiety')));
});

test('every social story scenario generates in both languages with personalisation', () => {
  for (const scenario of STORY_IDS) {
    for (const lang of ['en', 'ar']) {
      const s = generateStory({ scenario, name: 'Lina', lang, strategy: 'headphones' });
      assert.ok(s.pages.length >= 5);
      assert.ok(s.pages.join(' ').includes('Lina'));
      assert.ok(s.practice.options.some((o) => o.good));
    }
  }
});
