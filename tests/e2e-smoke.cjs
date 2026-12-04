// End-to-end smoke test + screenshot capture (optional; needs Playwright + Chromium).
// 1) cd mvp/frontend && npm run build && npm run preview     (serves http://localhost:4173)
// 2) node mvp/tests/e2e-smoke.cjs [baseUrl] [outDir]
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE = process.argv[2] || 'http://localhost:4173';
const OUT = process.argv[3] || path.join(__dirname, '..', '..', 'deliverables', 'deck-assets', 'screenshots');
const AXE = require.resolve('axe-core/axe.min.js', { paths: [path.join(__dirname, '..', 'frontend')] });
fs.mkdirSync(OUT, { recursive: true });

const results = [];
const check = (name, ok) => { results.push({ name, ok }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`); };

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 2, reducedMotion: 'no-preference' });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  const shot = (n) => page.screenshot({ path: path.join(OUT, n + '.png') });
  const axe = async (label) => {
    await page.addScriptTag({ path: AXE });
    const r = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa'] })).violations.map((v) => `${v.id} (${v.nodes.length})`));
    console.log(`axe ${label}: ${r.length ? r.join(', ') : 'no WCAG 2 A/AA violations'}`);
    return r;
  };
  const axeLog = {};

  await page.goto(BASE);
  check('home renders', await page.getByTestId('tile-feelings').isVisible());
  axeLog.home = await axe('home');
  await shot('01-home-en');

  // Flow 1: overwhelmed + too loud -> grounded supportive reply
  await page.getByTestId('tile-feelings').click();
  await page.getByTestId('emotion-overwhelmed').click();
  await page.getByTestId('chip-loud').click();
  await page.waitForTimeout(400); // let the selection transition finish
  axeLog.feelings = await axe('feelings');
  await shot('02-feelings');
  await page.getByTestId('feel-next').click();
  await page.getByTestId('buddy-msg').first().waitFor();
  const reply = await page.getByTestId('buddy-msg').first().innerText();
  check('supportive reply mentions quiet/break', /quiet|break/i.test(reply));
  axeLog.chat = await axe('chat');
  await shot('03-companion-reply');

  // Flow 2: calm mode
  await page.getByRole('button', { name: 'Breathe with me' }).first().click();
  check('calm mode shows breathing circle', await page.getByTestId('breath-circle').isVisible());
  await page.waitForTimeout(2200);
  axeLog.calm = await axe('calm');
  await shot('04-calm-breathing');

  // Flow 3: social story
  await page.getByRole('button', { name: /Home/ }).first().click();
  await page.getByTestId('tile-story').click();
  await page.getByTestId('scenario-join-game').click();
  await page.getByTestId('story-name').fill('Lina');
  await shot('05-story-setup');
  await page.getByTestId('make-story').click();
  check('story personalised with name', (await page.getByTestId('story-page').innerText()).includes('Lina'));
  await page.getByTestId('story-next').click();
  await page.getByTestId('story-next').click();
  await page.getByTestId('story-next').click();
  await shot('06-story-page');
  for (let i = 0; i < 3; i++) await page.getByTestId('story-next').click();
  await page.getByRole('button', { name: /Can I play too/ }).click();
  await shot('07-story-practice');
  axeLog.story = await axe('story');

  // Flow 4: safety escalation (bullying)
  await page.getByRole('button', { name: /Home/ }).first().click();
  await page.getByTestId('tile-feelings').click();
  await page.getByTestId('emotion-sad').click();
  await page.getByTestId('chip-unkind').click();
  await page.getByTestId('feel-next').click();
  await page.getByTestId('show-adult').waitFor();
  check('bullying shows trusted-adult escalation', /trusted adult/i.test(await page.getByTestId('buddy-msg').first().innerText()));
  await shot('08-safety-escalation');
  // typed text, urgent
  await page.getByTestId('chat-input').fill('a boy hit me');
  await page.getByTestId('chat-send').click();
  await page.waitForTimeout(300);
  check('typed danger escalates (urgent)', (await page.locator('.msg.safety.urgent').count()) > 0);
  await page.getByTestId('show-adult').last().click();
  check('adult card shown', await page.getByTestId('adult-card').isVisible());
  await shot('09-adult-card');
  axeLog.help = await axe('help');

  // Flow 5: Arabic / RTL
  await page.getByRole('button', { name: /Home/ }).first().click();
  await page.getByTestId('lang-toggle').click();
  check('RTL applied', (await page.evaluate(() => document.documentElement.dir)) === 'rtl');
  axeLog.homeAr = await axe('home-ar');
  await shot('10-home-ar-rtl');
  await page.getByTestId('tile-feelings').click();
  await page.getByTestId('emotion-lonely').click();
  await page.getByTestId('chip-left-out').click();
  await page.getByTestId('feel-next').click();
  await page.getByTestId('buddy-msg').first().waitFor();
  check('Arabic reply', /[؀-ۿ]/.test(await page.getByTestId('buddy-msg').first().innerText()));
  await shot('11-chat-ar');

  // Settings: low stimulation
  await page.getByTestId('lang-toggle').click();
  await page.getByRole('button', { name: /Home/ }).first().click();
  await page.getByRole('button', { name: /Settings/ }).click();
  await page.getByLabel('Low stimulation').check();
  await shot('12-low-stimulation');

  // Keyboard-only: Tab reaches tiles and Enter activates
  await page.goto(BASE);
  for (let i = 0; i < 6; i++) await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  check('keyboard navigation opens a screen', (await page.locator('h1').innerText()).length > 0);

  check('no console/page errors', errors.length === 0);
  if (errors.length) console.log(errors);
  fs.writeFileSync(path.join(OUT, 'e2e-results.json'), JSON.stringify({ date: new Date().toISOString(), results, axe: axeLog, errors }, null, 2));
  await browser.close();
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} checks passed`);
  process.exit(failed ? 1 : 0);
})();
