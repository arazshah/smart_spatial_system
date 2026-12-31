import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const directory = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(new URL('../../../../frontend/package.json', import.meta.url));
const { chromium } = require('@playwright/test');
const touchTargets = async (page,label) => {
  const small = await page.locator('.v3-page button:visible, .v3-page select:visible, .v3-page summary:visible, .v3-page .v3-check:visible').evaluateAll(nodes=>nodes.filter(node=>{
    const box=node.getBoundingClientRect();
    return box.width<44 || box.height<44;
  }).map(node=>({text:node.textContent.trim().slice(0,40),width:node.getBoundingClientRect().width,height:node.getBoundingClientRect().height})));
  if(small.length)throw new Error(`Small touch targets in ${label}: ${JSON.stringify(small)}`);
};
const server = spawn('python3',['-m','http.server','4182','--bind','127.0.0.1','--directory',path.resolve(directory,'../..')],{stdio:'ignore'});
let browser;
try {
  await delay(500);
  browser = await chromium.launch();
  for (const viewport of [{width:1280,height:900},{width:375,height:812}]) {
    const page = await browser.newPage({viewport,hasTouch:viewport.width<500});
    const errors = [];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('response',response=>{if(response.status()>=400)errors.push(`${response.status()} ${response.url()}`)});
    await page.goto('http://127.0.0.1:4182/screens/workbench-v3/prototype.html',{waitUntil:'domcontentloaded'});
    await page.locator('[data-a="go:analysis"]:visible').first().click();
    await page.getByRole('heading',{name:'Build an analysis'}).waitFor();
    if(viewport.width<500)await touchTargets(page,'analysis');
    await page.screenshot({path:path.join(directory,`analysis-${viewport.width}.png`),fullPage:true});
    await page.locator('#v3-input-confirm').check();
    await page.locator('[data-v3="preview-contract"]').click();
    await page.locator('[data-v3="start-run"]').click();
    await page.getByRole('heading',{name:'Observe your analysis'}).waitFor();
    if(viewport.width<500)await touchTargets(page,'execution');
    await page.locator('#v3-run-state').selectOption('waiting_for_input');
    await page.screenshot({path:path.join(directory,`clarification-${viewport.width}.png`),fullPage:true});
    await page.locator('#v3-answer').fill('Use value above 10');
    await page.locator('[data-v3="answer-question"]').click();
    await page.locator('#v3-run-state').selectOption('partially_succeeded');
    await page.locator('.v3-actions [data-a="go:results"]').click();
    await page.getByRole('heading',{name:'Requirement coverage'}).waitFor();
    if(viewport.width<500)await touchTargets(page,'results');
    await page.locator('[data-v3="pin-run"]').click();
    await delay(3600);
    await page.screenshot({path:path.join(directory,`preview-${viewport.width}.png`),fullPage:true});
    const overflow = await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);
    if(overflow)errors.push(`Horizontal overflow at ${viewport.width}`);
    if(errors.length)throw new Error(errors.join('\n'));
    await page.close();
  }
  console.log('v3 prototype QA passed: desktop and touch mobile, run flow, clarification, partial coverage and pin.');
} finally { await browser?.close(); server.kill(); }
