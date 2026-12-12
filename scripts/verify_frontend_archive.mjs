// Run after extracting the archive. Tests the shipped dist, not Vite source.
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import process from 'node:process';
const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium } = require('@playwright/test');
const directory = process.argv[2];
if (!directory) throw new Error('Provide the extracted dist directory.');
const server = spawn('python3',['-m','http.server','4199','--bind','127.0.0.1','--directory',directory],{stdio:'ignore'});
let browser;
try {
  browser = await chromium.launch();
  for (const viewport of [{width:1280,height:900},{width:375,height:812}]) {
    const page = await browser.newPage({viewport,hasTouch:viewport.width<500});
    await page.route(/\/(health|projects|uploads|requests)(\/.*)?$/,route=>route.fulfill({json:route.request().url().endsWith('/health')?{status:'ok'}:[]}));
    await page.goto('http://127.0.0.1:4199',{waitUntil:'domcontentloaded'});
    await page.getByTitle('Projects',{exact:true}).waitFor();
    for (const tool of ['Projects','Data Sources','History','Plugins','Settings']) {
      if (!await page.getByTitle(tool,{exact:true}).isVisible()) throw new Error(`Missing workbench tool: ${tool}`);
    }
    if (/[\u0600-\u06ff]/.test(await page.locator('body').innerText())) throw new Error('Unexpected non-English UI copy.');
    await page.close();
  }
  console.log('Extracted frontend archive smoke passed at desktop and mobile sizes.');
} finally { await browser?.close(); server.kill(); }
