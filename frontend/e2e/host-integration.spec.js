import { Buffer } from 'node:buffer';
import { readFile } from 'node:fs/promises';
import { expect,test } from '@playwright/test';

for (const expiryAt of ['query','outputs']) test(`host session and CSRF preserve the complete workbench on ${expiryAt} expiry`,async ({page,context})=>{
 await context.addCookies([{name:'session',value:'verified-cookie',url:'http://127.0.0.1:4173',httpOnly:true,sameSite:'Lax'}]);
 await page.addInitScript(()=>{
  window.__SMART_SPATIAL_HOST__={baseUrl:'/host/api',getHeaders:async()=>({'X-CSRF-Token':'csrf-test'}),onAuthError:({status})=>{window.authFailure=status;}};
 });
 let queries=0;
 const seen=[];
 await page.route('**/host/api/**',async route=>{
  const request=route.request();const path=new URL(request.url()).pathname.replace('/host/api','');
  seen.push(path);
  expect(request.headers()['cookie']).toContain('session=verified-cookie');
  expect(request.headers()['x-csrf-token']).toBe('csrf-test');
  expect(request.headers()['x-api-key']).toBeUndefined();
  const project={project_id:'p',name:'Private workspace',uploads:[],requests:[]};
  let body;
  if(path==='/health')body={status:'ok'};
  else if(path==='/projects')body=[project];
  else if(path==='/projects/p')body=project;
  else if(path==='/query'){
   if(queries++ && expiryAt==='query')return route.fulfill({status:401,body:'expired'});
   body={status:'success',request_id:queries===1?'r1':'r2',answer:queries===1?'Retained analysis result':'New response before secondary auth failure',outputs:{files:[],tables:[],vectors:[]}};
  }
  else if(path.includes('/r2/') && expiryAt==='outputs')return route.fulfill({status:403,body:'denied'});
  else if(path.endsWith('/map-layers'))body={layers:[]};
  else if(path.endsWith('/outputs'))body={request_id:'r1',files:[{filename:'binary.tif',path:'/private/runtime/binary.tif'}]};
  else if(path.endsWith('/outputs/files/binary.tif'))return route.fulfill({contentType:'application/octet-stream',body:Buffer.from([0,255,1,128])});
  else if(path==='/plugins')body=[{plugin_id:'buffer_analysis',enabled:true,capability_count:1,capabilities:[],config_exists:true}];
  else if(path.endsWith('/config'))body={editable:true,parsed:{default_distance:100},raw_yaml:'default_distance: 100\n'};
  else body=[];
  await route.fulfill({json:body});
 });
 // External basemap availability is not part of this local gateway test.
 await page.route(/https:\/\/.*(tile.openstreetmap.org|basemaps.cartocdn.com).*/,route=>route.abort());
 await page.goto('/');
 await expect(page.getByText('Private workspace',{exact:true}).first()).toBeVisible();
 const query=page.locator('.command-input-wrap textarea');
 await query.fill('Display the points');
 await page.locator('.command-run-button').click();
 await expect(page.getByText('Retained analysis result',{exact:true}).first()).toBeVisible();
 await page.getByRole('navigation',{name:'Inspector tabs'}).getByRole('button',{name:/Outputs/}).click();
 const [download]=await Promise.all([
  page.waitForEvent('download'),
  page.getByText('Download output',{exact:true}).click(),
 ]);
 await expect.poll(()=>seen.includes('/requests/r1/outputs/files/binary.tif')).toBe(true);
 expect([...await readFile(await download.path())]).toEqual([0,255,1,128]);
 await page.getByRole('button',{name:'◷ Summary',exact:true}).click();
 await query.fill('Keep this draft when the session expires');
 await page.locator('.command-run-button').click();
 await expect(page.getByText(/session has expired|do not have permission/i).first()).toBeVisible();
 await expect(query).toHaveValue('Keep this draft when the session expires');
 await expect(page.getByText('Retained analysis result',{exact:true}).first()).toBeVisible();
 expect(await page.evaluate(()=>window.authFailure)).toBe(expiryAt==='query'?401:403);
 for(const tool of ['Projects','Data Sources','History','Plugins','Settings']){
  await page.getByTitle(tool,{exact:true}).click();
  await expect(page.locator('.wb-drawer')).toBeVisible();
 }
 await expect(page.locator('body')).not.toContainText(/[\u0600-\u06ff]/);
 expect(seen).toContain('/query');
});
