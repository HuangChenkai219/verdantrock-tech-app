// Verification tooling only; uses the Codex bundled Playwright/pngjs, never shipped in app.
import { createRequire } from 'node:module';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createServer } from 'node:http';
import { resolve, extname, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createServer as createTcpServer } from 'node:net';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(resolve(process.env.CODEX_NODE_MODULES, 'playwright/package.json'));
const { chromium } = require('playwright');
const { PNG } = require('pngjs');
const manifest = JSON.parse(await readFile(resolve(root, 'evidence/baseline/manifest.json')));
const mode = process.argv[2] || 'baseline';
const out = resolve(root, 'evidence/actual', mode);
await mkdir(out, { recursive: true });
await mkdir(resolve(root, 'evidence/diffs', mode), { recursive: true });
const results = { mode, platform: process.platform, routes: [], extra: [], errors: [], network: [], checks: {} };
let child, server, browser;
let page;
try {
  if (mode === 'native') {
    const reservation = createTcpServer();
    await new Promise(r => reservation.listen(0, '127.0.0.1', r));
    const debugPort = reservation.address().port;
    await new Promise(r => reservation.close(r));
    const executable = resolve(root, 'src-tauri/target/debug/verdantrock-desktop.exe');
    results.executableSha256 = createHash('sha256').update(await readFile(executable)).digest('hex');
    child = spawn(executable, [], {
      cwd: root, stdio: 'ignore', env: { ...process.env,
        WEBVIEW2_USER_DATA_FOLDER: resolve(out, `profile-${debugPort}`),
        WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: `--remote-debugging-port=${debugPort}` }
    });
    results.processId = child.pid;
    results.debugPort = debugPort;
    let last;
    for (let i = 0; i < 50; i++) {
      try { browser = await chromium.connectOverCDP(`http://127.0.0.1:${debugPort}`); break; }
      catch (e) { last = e; await new Promise(r => setTimeout(r, 400)); }
    }
    if (!browser) throw last;
    const context = browser.contexts()[0];
    page = context.pages()[0] || await context.waitForEvent('page');
    await page.waitForFunction(() => location.origin === 'http://tauri.localhost' && !!document.querySelector('#root input'));
    await page.waitForLoadState('domcontentloaded');
  } else {
    const base = resolve(root, mode === 'baseline' ? '.baseline-build' : 'dist');
    server = createServer(async (req, res) => {
      const path = resolve(base, '.' + decodeURIComponent(req.url.split('?')[0]));
      if (!path.startsWith(base + '/') && !path.startsWith(base + '\\') && path !== base) { res.writeHead(403).end(); return; }
      let file = path;
      let data;
      try { data = await readFile(file); } catch { file = resolve(base, 'index.html'); data = await readFile(file); }
      res.setHeader('Content-Type', ({'.html':'text/html','.js':'text/javascript','.css':'text/css'})[extname(file)] || 'application/octet-stream');
      res.end(data);
    });
    const port = mode === 'baseline' ? 18766 : 18767;
    await new Promise((r, reject) => { server.once('error', reject); server.listen(port, '127.0.0.1', r); });
    browser = await chromium.launch({ channel: 'chrome', headless: true });
    page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    await page.goto(`http://127.0.0.1:${port}`);
  }
  page.on('pageerror', e => results.errors.push(e.message));
  page.on('request', req => { if (!/^(http:\/\/(127\.0\.0\.1|tauri\.localhost)|tauri:|data:|ipc:|http:\/\/ipc\.localhost)/.test(req.url())) results.network.push(req.url()); });
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  results.userAgent = await page.evaluate(() => navigator.userAgent);
  results.origin = await page.evaluate(() => location.origin);
  if (mode === 'native') {
    assert.equal(results.origin, 'http://tauri.localhost');
    assert.ok(await page.evaluate(() => !!window.__TAURI_INTERNALS__));
  }
  const origin = results.origin;
  const routeTo = async route => {
    if (mode === 'baseline') await page.goto(origin + route);
    else await page.goto(origin + '/#' + route);
    await page.waitForTimeout(550);
  };
  const snap = async filename => {
    const buffer = await page.screenshot({ path: resolve(out, filename), animations: 'disabled', scale: 'css' });
    const original = PNG.sync.read(await readFile(resolve(root, 'evidence/baseline/screenshots', filename)));
    const current = PNG.sync.read(buffer);
    let count = 0;
    const diff = new PNG({ width: current.width, height: current.height });
    assert.equal(current.width, original.width); assert.equal(current.height, original.height);
    for (let p = 0; p < current.data.length; p += 4) {
      const different = current.data[p] !== original.data[p] || current.data[p+1] !== original.data[p+1] || current.data[p+2] !== original.data[p+2];
      if (different) count++;
      diff.data[p] = different ? 255 : current.data[p];
      diff.data[p+1] = different ? 0 : current.data[p+1];
      diff.data[p+2] = different ? 100 : current.data[p+2]; diff.data[p+3] = 255;
    }
    await writeFile(resolve(root, 'evidence/diffs', mode, filename), PNG.sync.write(diff));
    return { filename, differentPixels: count, fraction: count/(current.width*current.height) };
  };
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.reload(); await page.waitForTimeout(400);
  results.extra.push(await snap('00-login.png'));
  if (mode === 'baseline') {
    await page.evaluate(() => localStorage.setItem('app-session','1'));
    await page.reload();
  } else {
    // A legacy mock session must not silently become a D1/employee session.
    await page.evaluate(() => localStorage.setItem('app-session','1'));
    await page.reload();
    assert.ok(await page.getByText('进入隔离演示', { exact: true }).isVisible());
    await page.locator('input').nth(0).fill('D1 演示');
    await page.locator('input[type=password]').fill('demo-only');
    await page.getByRole('button', { name: '进入隔离演示', exact: true }).click();
    await page.waitForTimeout(650);
    results.checks.explicit_demo_entry = true;
    results.checks.no_password_stored = await page.evaluate(() => !JSON.stringify({ ...localStorage, ...sessionStorage }).includes('demo-only'));
    assert.ok(results.checks.no_password_stored);
  }
  for (const item of manifest.routes) {
    await routeTo(item.route);
    assert.ok(await page.locator('main').isVisible());
    const state = await page.evaluate(() => ({ heading: [...document.querySelectorAll('h1,h2')].map(x => x.textContent),
      nav: [...document.querySelectorAll('.sidebar a')].length,
      width: innerWidth, height: innerHeight, bodyScroll: [document.body.scrollWidth, document.body.clientWidth] }));
    results.routes.push({ route: item.route, ...state, ...await snap(item.filename) });
  }
  await routeTo('/leads/tasks');
  await page.getByRole('button', { name: '新建采集任务' }).click();
  assert.ok(await page.locator('[role=dialog]').isVisible());
  results.extra.push(await snap('23-create-task-modal.png'));
  await page.getByRole('button', { name: '取消', exact: true }).click();
  await page.getByRole('button', { name: '详情', exact: true }).first().click();
  assert.ok(await page.locator('.drawer').isVisible());
  results.extra.push(await snap('24-task-drawer.png'));
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('.drawer').count(), 0);
  results.checks.modal_drawer_escape = true;
  await page.getByRole('button', {name:'切换为深色模式',exact:true}).click();
  await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark');
  await routeTo('/leads/tasks');
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
  results.extra.push(await snap('25-dark-tasks.png'));
  results.checks.dark_theme = true;
  if (mode !== 'baseline') {
    await page.getByRole('button', { name: '详情', exact: true }).first().click();
    await page.getByRole('button', { name: '保存修改', exact: true }).click();
    assert.match(await page.locator('.toast-host').innerText(), /未提交后台/);
    assert.equal(await page.locator('.toast--success').count(), 0);
    await page.keyboard.press('Escape');
    results.checks.honest_business_feedback = true;
    await routeTo('/leads/database');
    await page.locator('a[target=_blank]').first().click();
    await page.getByRole('alert').waitFor({state:'visible'});
    assert.equal(page.context().pages().length, 1);
    await page.getByRole('alert').getByRole('button', { name: '关闭' }).click();
    results.checks.external_link_blocked = true;
    if (mode === 'native') {
      const violations = await page.evaluate(async () => {
        const checks = {};
        try { await fetch('https://example.com'); checks.network = 'unexpected'; } catch { checks.network = 'blocked'; }
        try { await window.__TAURI_INTERNALS__.invoke('plugin:fs|read_text_file', { path: 'C:/Windows/win.ini' }); checks.fs = 'unexpected'; } catch { checks.fs = 'blocked'; }
        try { await window.__TAURI_INTERNALS__.invoke('plugin:shell|execute', { program: 'cmd' }); checks.shell = 'unexpected'; } catch { checks.shell = 'blocked'; }
        return checks;
      });
      assert.deepEqual(violations, { network: 'blocked', fs: 'blocked', shell: 'blocked' });
      results.checks.native_rejections = violations;
    }
    results.checks.sizes = [];
    for (const [width,height] of [[1280,800],[1920,1080],[1024,700]]) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width,height,deviceScaleFactor:1,mobile:false });
      await routeTo('/leads/tasks');
      assert.ok(await page.getByRole('button', {name:'新建采集任务'}).isVisible());
      await page.screenshot({path:resolve(out,`size-${width}x${height}.png`)});
      results.checks.sizes.push([width,height]);
    }
  }
  assert.equal(results.errors.length, 0);
  // Explicit CSP rejection probes may emit a request event but cannot reach the wire.
  results.completed = true;
} finally {
  await writeFile(resolve(root, `evidence/${mode}-verification.json`), JSON.stringify(results,null,2));
  if (browser) await browser.close();
  if (server) server.close();
  if (child) child.unref(); // Native window remains for OS window-state checks and a normal close.
}
console.log(JSON.stringify({mode,routes:results.routes.length,extra:results.extra.length,checks:results.checks,errors:results.errors}));
