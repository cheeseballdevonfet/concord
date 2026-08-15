// Phase 5 of docs/SPRINT_E2E_PLAN.md - THE DEPLOYED SITE, in a real browser.
//
// WHY THIS IS A TRACKED SCRIPT AND NOT A THROWAWAY. FM-10 (s98): "hosted"
// names two independent things - the DATABASE a local script writes to, and
// the DEPLOYMENT only a push updates. Local code passing its gates says
// NOTHING about what the deployed site does, and a screenshot of a local
// dev server says nothing either. This drives the real URL over the real
// network as a real role, so the claim "verified on hosted" has one meaning.
//
// It is READ-ONLY by construction: it logs in, navigates, screenshots and
// measures. It clicks no action button, so it cannot generate, stage, or
// settle anything (seam (b) and (c) untouched).
//
// CREDENTIALS come from the environment (CONCORD_UI_USER / CONCORD_UI_PASS),
// never from the command line - an argv password lands in shell history and
// in the process list. scripts/verify_deployed.ps1 prompts for them.
//
// USAGE (normally via scripts/verify_deployed.ps1):
//   node scripts/deployed_sweep.cjs <out-dir> [base-url]
const fs = require('fs');
const path = require('path');

const ROOT = path.dirname(__dirname);
const PW = path.join(ROOT, 'frontend', 'node_modules', 'playwright-core');
if (!fs.existsSync(PW)) {
  console.error('playwright-core is not installed. Run this through '
                + 'scripts/verify_deployed.ps1, which installs it for the '
                + 'run and removes it afterwards.');
  process.exit(2);
}
const { chromium } = require(PW);

const CHROME = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
].find((p) => fs.existsSync(p));

const OUT = process.argv[2];
const BASE = (process.argv[3] || 'https://concord-81gy.onrender.com')
  .replace(/\/+$/, '');
const USER = process.env.CONCORD_UI_USER;
const PASS = process.env.CONCORD_UI_PASS;

// Every screen, in the order a human walks them.
//
// THE PATHS ARE COPIED FROM frontend/src/App.tsx, NOT GUESSED. The router
// ends in <Route path="*" element={<Navigate to="/dashboard" />}>, so a wrong
// path does not 404 - it silently renders the DASHBOARD and the sweep records
// a healthy-looking screenshot of the wrong screen. The first version of this
// list guessed '/grids' (the real route is '/rate-grids') and produced
// exactly that. If a route is renamed, fix it HERE and check the heading in
// the screenshot, because nothing else will tell you.
const SCREENS = [
  ['dashboard', '/dashboard'],
  ['closure', '/closure'],
  ['payout', '/payout'],
  ['approvals', '/approvals'],
  ['reconcile', '/reconcile'],
  ['invoices', '/invoices'],
  ['ledger', '/ledger'],
  ['reports', '/reports'],
  ['rate-grids', '/rate-grids'],
  ['mis-mappings', '/mis-mappings'],
  ['vendor-sync', '/vendor-sync'],
  ['calc-config', '/calc-config'],
  ['partners', '/partners'],
  ['notifications', '/notifications'],
  ['audit', '/audit'],
];

(async () => {
  if (!CHROME) { console.error('no system Chrome found'); process.exit(2); }
  if (!USER || !PASS) {
    console.error('set CONCORD_UI_USER and CONCORD_UI_PASS (see '
                  + 'scripts/verify_deployed.ps1)');
    process.exit(2);
  }
  fs.mkdirSync(OUT, { recursive: true });

  const browser = await chromium.launch({ executablePath: CHROME,
                                          headless: true });
  const page = await browser.newPage({ viewport: { width: 1600,
                                                   height: 1100 } });
  const errors = [];
  const note = (m) => errors.push(`[${page.url()}] ${m}`.slice(0, 300));
  page.on('console', (m) => { if (m.type() === 'error') note(m.text()); });
  page.on('pageerror', (e) => note(String(e)));

  const timings = [];
  const timed = async (label, fn) => {
    const t0 = Date.now();
    await fn();
    const ms = Date.now() - t0;
    timings.push([label, ms]);
    console.log(`  ${String(ms).padStart(7)} ms  ${label}`);
  };

  console.log(`TARGET: ${BASE}   (the DEPLOYED site, not a local server)`);
  console.log('');
  console.log('TIMINGS - what a human actually waits for:');

  await timed('GET /login (cold dyno spins up here)', async () => {
    await page.goto(`${BASE}/login`, { waitUntil: 'networkidle',
                                       timeout: 240000 });
  });

  // The 403 the login page's own probe logs before anyone signs in is
  // EXPECTED - it is the API refusing an unauthenticated read. Clear it so a
  // real error later is not lost in it.
  errors.length = 0;

  await timed('sign in', async () => {
    // The real ids on the login screen (LoginScreen.tsx). Deliberately NOT
    // input[name=...] - the fields carry no name attribute, and a guessed
    // selector fails 30s later as a timeout rather than as "wrong selector".
    await page.waitForSelector('#login-user', { state: 'visible',
                                                timeout: 120000 });
    await page.fill('#login-user', USER);
    await page.fill('#login-pass', PASS);
    await page.click('button[type="submit"]');
    await page.waitForURL((u) => !String(u).includes('/login'),
                          { timeout: 120000 });
    await page.waitForLoadState('networkidle');
  });

  // the post-login curtain animates over the workspace
  await page.waitForFunction(
    () => !/Opening your workspace/.test(document.body.innerText),
    null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(2500);

  const seen = [];
  for (const [name, route] of SCREENS) {
    try {
      await timed(`nav ${route}`, async () => {
        await page.goto(BASE + route, { waitUntil: 'networkidle',
                                        timeout: 150000 });
        await page.waitForTimeout(1800);
      });
      await page.screenshot({ path: path.join(OUT, `deployed-${name}.png`),
                              fullPage: true });
      const body = await page.innerText('body');
      // The heading is the only thing that proves the route rendered the
      // screen it names - see the catch-all note on SCREENS above.
      const heading = (await page.locator('h1').first().innerText()
        .catch(() => '')).replace(/\s+/g, ' ').trim().slice(0, 40);
      seen.push({ screen: name, route, heading,
                  landed: page.url().replace(BASE, ''),
                  chars: body.length,
                  blank: body.trim().length < 200 });
    } catch (e) {
      seen.push({ screen: name, route, error: String(e).slice(0, 140) });
      console.log(`  FAILED ${route}: ${String(e).slice(0, 140)}`);
    }
  }

  console.log('');
  console.log('SCREENS (blank=true means it rendered nothing - a defect):');
  seen.forEach((s) => console.log('  ' + JSON.stringify(s)));

  const nav = timings.filter(([l]) => l.startsWith('nav '))
    .map(([, ms]) => ms).sort((a, b) => a - b);
  if (nav.length) {
    console.log('');
    console.log(`nav ms: min ${nav[0]} | median ${nav[nav.length >> 1]} `
                + `| max ${nav[nav.length - 1]}`);
  }

  console.log('');
  console.log(`CONSOLE ERRORS after sign-in: ${errors.length || 'none'}`);
  errors.slice(0, 15).forEach((e) => console.log('   ' + e));

  console.log('');
  console.log(`screenshots: ${OUT}`);
  await browser.close();
  const bad = seen.filter((s) => s.error || s.blank).length;
  process.exit(bad || errors.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
