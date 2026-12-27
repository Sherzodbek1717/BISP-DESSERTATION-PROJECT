// Check every page for accessibility problems (axe-core, WCAG 2.2 levels A and AA) and for sideways scrolling.
//
//   npm install --no-save playwright axe-core && npx playwright install chromium
//   python manage.py seed_demo --reset && python manage.py runserver       (in another terminal)
//   node scripts/accessibility.js http://127.0.0.1:8000
//
// It logs in with the demo accounts, so use it only on a copy with demo data.
const fs = require('fs');
const { chromium } = require('playwright');

const BASE = process.argv[2] || 'http://127.0.0.1:8000';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const RULES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const AXE_WIDTHS = [1440, 390];
const LAYOUT_WIDTHS = [320, 360, 390, 768, 1024, 1280, 1440, 1920];
const SEARCH = '/loads/search/?origin=Dallas%2C+TX&dh_o=100';

// A page whose address depends on the data is found by opening a list and following a link.
const follow = (list, selector) => async (page) => {
  await page.goto(BASE + list);
  return page.locator(selector).first().getAttribute('href');
};

const PAGES = {
  visitor: { Login: '/login/', Register: '/register/' },
  dispatcher: {
    'Search loads': '/loads/search/', 'Search results': `${SEARCH}&equipment=V`, 'Search trucks': '/trucks/search/?origin=Dallas%2C+TX&dh_o=150',
    'My truck posts': '/my-trucks/', 'Post a truck': '/my-trucks/new/', Mailbox: '/copilot/mailbox/', Calls: '/copilot/calls/',
    'Broker directory': '/brokers/', 'Broker page': follow('/brokers/', 'main a[href^="/brokers/"]:not([href="/brokers/new/"])'),
    'Status board': '/board/', 'Booked loads': '/loads/', 'Load offer': '/loads/new/',
    'Load page': follow('/loads/', 'main a[href^="/loads/"]:not([href*="new"]):not([href*="search"])'),
    Drivers: '/drivers/', Trucks: '/trucks/', Profile: '/profile/',
    'Email broker': follow(SEARCH, 'a[href^="/copilot/email/"]'), 'Call assistant': follow(SEARCH, 'a[href^="/copilot/call/"]'),
  },
  manager: { Dashboard: '/dashboard/', Reports: '/reports/' },
  broker: { 'My load posts': '/my-loads/', 'Post a load': '/my-loads/new/' },
  admin: { Users: '/users/', 'Engine settings': '/settings/' },
};

async function checkPage(page, name, url) {
  const problems = [];
  const onError = (error) => problems.push(`script error: ${error}`);
  page.on('pageerror', onError);
  for (const width of AXE_WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    const response = await page.goto(BASE + url);
    if (response.status() !== 200) problems.push(`status ${response.status()}`);
    await page.evaluate(AXE);
    const result = await page.evaluate((rules) => axe.run(document, { runOnly: rules, rules: { 'target-size': { enabled: true } } }), RULES);
    for (const v of result.violations) problems.push(`${width} px: ${v.help} (${v.nodes.length} elements, e.g. ${v.nodes[0].target.join(' ')})`);
  }
  for (const width of LAYOUT_WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForTimeout(40);
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (extra > 0) problems.push(`${width} px: scrolls sideways by ${extra} px`);
  }
  page.off('pageerror', onError);
  return { name, problems };
}

async function checkRole(browser, role, pages) {
  const context = await browser.newContext();
  const page = await context.newPage();
  if (role !== 'visitor') {
    await page.goto(`${BASE}/login/`);
    await page.fill('[name=username]', role);
    await page.fill('[name=password]', 'demo12345');
    await page.press('[name=password]', 'Enter');
    await page.waitForURL((url) => !url.pathname.startsWith('/login'));
  }
  const results = [];
  for (const [name, target] of Object.entries(pages)) {
    results.push(await checkPage(page, name, typeof target === 'function' ? await target(page) : target));
  }
  await context.close();
  return results;
}

(async () => {
  const browser = await chromium.launch();
  const results = (await Promise.all(Object.entries(PAGES).map(([role, pages]) => checkRole(browser, role, pages)))).flat();
  await browser.close();
  const bad = results.filter((r) => r.problems.length);
  for (const { name, problems } of bad) console.log(`${name}\n  ${problems.join('\n  ')}`);
  console.log(`${results.length} pages checked, ${bad.length} with a problem`);
  process.exitCode = bad.length ? 1 : 0;
})();
