import { Buffer } from 'node:buffer';
import { readFile } from 'node:fs/promises';
import { expect,test } from '@playwright/test';

for (const expiryAt of ['query','outputs']) test(`host session, CSRF and workspace survive ${expiryAt} expiry`,async ({page,context}) => {
  await context.addCookies([{name:'session',value:'verified-cookie',url:'http://127.0.0.1:4173',httpOnly:true,sameSite:'Lax'}]);
  await page.addInitScript(() => {window.__SMART_SPATIAL_HOST__={baseUrl:'/host/api',getHeaders:async()=>({'X-CSRF-Token':'csrf-test'}),onAuthError:({status})=>{window.authFailure=status;}};});
  let queries=0;
  const seen=[];
  await page.route('**/host/api/**',async route => {
    const request=route.request(); const path=new URL(request.url()).pathname.replace('/host/api','');
    seen.push(path);
    expect(request.headers().cookie).toContain('session=verified-cookie');
    expect(request.headers()['x-csrf-token']).toBe('csrf-test');
    expect(request.headers()['x-api-key']).toBeUndefined();
    let body=[];
    if(path==='/projects') body=[{project_id:'p',name:'Private workspace'}];
    else if(path==='/projects/p/data-sources') body=[{upload_id:'u1',name:'Sites',kind:'vector',status:'ready',crs:'EPSG:4326'}];
    else if(path==='/query') {
      expect(JSON.parse(request.postData()).inputs).toEqual({vector_ref:'u1'});
      if(queries++ && expiryAt==='query') return route.fulfill({status:401,body:'expired'});
      body={status:'success',request_id:queries===1?'r1':'r2',answer:queries===1?'Retained analysis result':'New response',outputs:{files:[],tables:[],vectors:[]}};
    }
    else if(path.includes('/r2/') && expiryAt==='outputs') return route.fulfill({status:403,body:'denied'});
    else if(path.endsWith('/map-layers')) body={layers:[]};
    else if(path.endsWith('/outputs')) body={request_id:'r1',files:[{filename:'binary.tif'}]};
    else if(path.endsWith('/outputs/files/binary.tif')) return route.fulfill({contentType:'application/octet-stream',body:Buffer.from([0,255,1,128])});
    await route.fulfill({json:body});
  });
  await page.goto('/');
  await expect(page.getByText('Private workspace',{exact:true}).first()).toBeVisible();
  await page.locator('.cg-rail button:visible,.cg-mobile-nav button:visible').filter({hasText:'Analysis'}).first().click();
  const input=page.getByLabel('Input dataset');
  await expect(input.locator('option[value="u1"]')).toHaveCount(1);
  await input.selectOption('u1');
  const query=page.getByLabel('What would you like to analyze?');
  await query.fill('Display the points');
  await page.getByRole('button',{name:'Run analysis'}).click();
  await expect(page.getByText('Retained analysis result',{exact:true})).toBeVisible();
  await page.getByRole('tab',{name:'Files'}).click();
  const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:/binary.tif/}).click()]);
  expect([...await readFile(await download.path())]).toEqual([0,255,1,128]);
  await page.locator('.cg-rail button:visible,.cg-mobile-nav button:visible').filter({hasText:'Analysis'}).first().click();
  await query.fill('Keep this draft when the session expires');
  await page.getByRole('button',{name:'Run analysis'}).click();
  await expect(page.getByRole('alert').first()).toBeVisible();
  if(expiryAt==='outputs') await page.locator('.cg-rail button:visible,.cg-mobile-nav button:visible').filter({hasText:'Analysis'}).first().click();
  await expect(query).toHaveValue('Keep this draft when the session expires');
  expect(await page.evaluate(()=>window.authFailure)).toBe(expiryAt==='query'?401:403);
  for(const name of ['Map','Projects','Data','Analysis']) {
    await page.locator('.cg-rail button:visible,.cg-mobile-nav button:visible').filter({hasText:name}).first().click();
    await expect(page.getByRole('main')).toBeVisible();
  }
  if(test.info().project.name==='mobile') await page.getByRole('button',{name:'More workspace views'}).click();
  if(test.info().project.name==='mobile') await page.getByRole('menuitem',{name:'History'}).click();
  else await page.locator('.cg-rail button').filter({hasText:'History'}).click();
  await expect(page.getByRole('main')).toBeVisible();
  await expect(page.locator('body')).not.toContainText(/[\u0600-\u06ff]/);
  expect(seen).toContain('/query');
});
