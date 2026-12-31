// Run after extracting the archive. Tests the shipped dist under a real subpath and CSP.
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';

const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium } = require('@playwright/test');
const directory = path.resolve(process.argv[2] || '');
if (!process.argv[2]) throw new Error('Provide the extracted dist directory.');
const contentTypes = {'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.ttf':'font/ttf','.png':'image/png','.json':'application/json'};
const server = createServer(async (request,response) => {
  response.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'");
  const url = new URL(request.url || '/', 'http://127.0.0.1');
  let relative = url.pathname.replace(/^\/workbench\/?/, '');
  if (!relative) relative = 'index.html';
  const file = path.resolve(directory, relative);
  if (!file.startsWith(`${directory}${path.sep}`)) {response.writeHead(400).end();return;}
  try {const info = await stat(file); if (!info.isFile()) throw new Error('not a file'); const body = await readFile(file); response.writeHead(200,{'Content-Type':contentTypes[path.extname(file)] || 'application/octet-stream'}).end(body);}
  catch {response.writeHead(404).end('not found');}
});
await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
const address = server.address();
const origin = `http://127.0.0.1:${address.port}`;
let browser;
try {
  browser = await chromium.launch();
  for (const viewport of [{width:1280,height:900},{width:375,height:812}]) {
    const page = await browser.newPage({viewport,hasTouch:viewport.width<500});
    const errors = [];
    page.on('pageerror',error=>errors.push(error.message));
    await page.route(`${origin}/projects`,route=>route.fulfill({json:[]}));
    await page.goto(`${origin}/workbench/`,{waitUntil:'domcontentloaded'});
    await page.getByRole('heading',{name:'Projects',exact:true}).waitFor();
    for (const tool of ['Map','Projects','Data','Analysis']) {
      if (!await page.locator('.cg-rail button:visible,.cg-mobile-nav button:visible').filter({hasText:tool}).first().isVisible()) throw new Error(`Missing workbench tool: ${tool}`);
    }
    if (viewport.width<500) await page.getByRole('button',{name:'More workspace views'}).click();
    const history = viewport.width<500 ? page.getByRole('menuitem',{name:'History'}) : page.locator('.cg-rail button').filter({hasText:'History'});
    const results = viewport.width<500 ? page.getByRole('menuitem',{name:'Results'}) : page.locator('.cg-rail button').filter({hasText:'Results'});
    await history.waitFor(); await results.waitFor();
    await page.locator('.cg-top-right button').click();
    await page.getByRole('heading',{name:'Account'}).waitFor();
    if (/[\u0600-\u06ff]/.test(await page.locator('body').innerText())) throw new Error('Unexpected non-English UI copy.');
    if (errors.length) throw new Error(`Browser errors: ${errors.join('; ')}`);
    await page.close();
  }
  console.log('Extracted frontend archive passed desktop/mobile subpath and CSP smoke.');
} finally { await browser?.close(); await new Promise(resolve=>server.close(resolve)); }
