// End-to-end smoke test + screenshot capture at the 375x812 mobile reference size
// (optional; needs Playwright + Chromium). Runs in a desktop browser emulating a phone;
// it is not a real-device test.
// 1) cd mvp/frontend && npm run build && npm run preview     (serves http://localhost:4173)
// 2) node mvp/tests/e2e-smoke.cjs [baseUrl] [outDir]
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE = process.argv[2] || 'http://localhost:4173';
const OUT = process.argv[3] || path.join(__dirname, '..', '..', 'design', 'screenshots-mobile');
const AXE = require.resolve('axe-core/axe.min.js', { paths: [path.join(__dirname, '..', 'frontend')] });
fs.mkdirSync(OUT, { recursive: true });

const results = [];
const check = (name, ok) => { results.push({ name, ok }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`); };

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 375, height: 812 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, reducedMotion: 'no-preference' });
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
  // Every visible interactive element must be at least 44x44 CSS px; no sideways scrolling.
  const smallTargets = [];
  const audit = async (label) => {
    const r = await page.evaluate(() => {
      const bad = [];
      document.querySelectorAll('button, a[href], input, select, [role="radio"], [role="switch"]').forEach((el) => {
        const b = el.getBoundingClientRect();
        if (!b.width || !b.height) return;
        if (el.classList.contains('skip')) return;
        const target = el.closest('label') || el; // a checkbox's label is its touch target
        const tb = target.getBoundingClientRect();
        if (tb.width < 44 || tb.height < 44) bad.push(`${el.tagName.toLowerCase()} "${(el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 30)}" ${Math.round(tb.width)}x${Math.round(tb.height)}`);
      });
      return { bad, overflow: document.documentElement.scrollWidth > window.innerWidth + 1 };
    });
    r.bad.forEach((b) => smallTargets.push(`${label}: ${b}`));
    if (r.overflow) smallTargets.push(`${label}: horizontal overflow`);
  };

  await page.goto(BASE);
  check('home renders', await page.getByTestId('tile-feelings').isVisible());
  axeLog.home = await axe('home');
  await audit('home');
  await shot('01-home-en');

  // Flow 1: overwhelmed + too loud -> grounded supportive reply
  await page.getByTestId('tile-feelings').click();
  await page.getByTestId('emotion-overwhelmed').click();
  await page.getByTestId('chip-loud').click();
  await page.waitForTimeout(400); // let the selection transition finish
  axeLog.feelings = await axe('feelings');
  await audit('feelings');
  await shot('02-feelings');
  await page.getByTestId('feel-next').click();
  await page.getByTestId('buddy-msg').first().waitFor();
  const reply = await page.getByTestId('buddy-msg').first().innerText();
  check('supportive reply mentions quiet/break', /quiet|break/i.test(reply));
  axeLog.chat = await axe('chat');
  await audit('chat');
  await shot('03-companion-reply');

  // Flow 2: calm mode
  await page.getByRole('button', { name: 'Breathe with me' }).first().click();
  check('calm mode shows breathing circle', await page.getByTestId('breath-circle').isVisible());
  await page.waitForTimeout(2200);
  axeLog.calm = await axe('calm');
  await audit('calm');
  await shot('04-calm-breathing');

  // Flow 3: social story
  await page.getByRole('button', { name: /Home/ }).first().click();
  await page.getByTestId('tile-story').click();
  await page.getByTestId('scenario-join-game').click();
  await page.getByTestId('story-name').fill('Lina');
  await audit('story');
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
  await audit('help');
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
  await page.getByTestId('open-settings').click();
  check('settings screen opens', await page.getByRole('heading', { level: 1, name: 'Settings' }).isVisible());
  axeLog.settings = await axe('settings');
  await audit('settings');
  await shot('12-settings');
  await page.getByLabel('Low stimulation').check();
  await page.getByTestId('nav-feelings').click();
  await shot('13-low-stimulation');
  // Sound off hides read-aloud; reduced motion keeps the breathing circle still
  await page.getByTestId('open-settings').click();
  await page.getByLabel('Low stimulation').uncheck();
  await page.getByTestId('setting-sound').uncheck();
  await page.getByTestId('setting-reduceMotion').check();
  await page.getByTestId('nav-calm').click();
  check('sound off hides read-aloud buttons', (await page.getByRole('button', { name: /Read aloud/ }).count()) === 0);
  await page.waitForTimeout(1200);
  const tf = await page.getByTestId('breath-circle').evaluate((el) => getComputedStyle(el).transform);
  check('reduced motion keeps breathing circle still', tf === 'none');
  await shot('14-calm-reduced-motion');
  await page.getByTestId('lang-toggle').click();
  await page.getByTestId('open-settings').click();
  await audit('settings-ar');
  await shot('15-settings-ar');
  await page.getByTestId('lang-toggle').click();

  // Keyboard-only: Tab reaches tiles and Enter activates
  await page.goto(BASE);
  for (let i = 0; i < 6; i++) await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  check('keyboard navigation opens a screen', (await page.locator('h1').innerText()).length > 0);

  check('touch targets >= 44px and no sideways scroll', smallTargets.length === 0);
  if (smallTargets.length) console.log(smallTargets);
  check('no console/page errors', errors.length === 0);
  if (errors.length) console.log(errors);
  fs.writeFileSync(path.join(OUT, 'e2e-results.json'), JSON.stringify({ date: new Date().toISOString(), viewport: '375x812 emulated', results, axe: axeLog, smallTargets, errors }, null, 2));
  await browser.close();
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} checks passed`);
  process.exit(failed ? 1 : 0);
})();
