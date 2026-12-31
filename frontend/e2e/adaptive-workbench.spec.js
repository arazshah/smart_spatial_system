import { expect,test } from '@playwright/test';

test('adaptive run asks for clarification and presents partial coverage',async ({page}) => {
  await page.addInitScript(() => {window.__SMART_SPATIAL_HOST__={baseUrl:'/host/api',capabilities:{adaptiveRuns:true,goalRevisions:true,conversationPreferences:true},policy:{'analysis-runs.read':true,'analysis-runs.execute':true,'analysis-runs.export':true,'analysis-runs.respond':true,'analysis-runs.cancel':true},getHeaders:async()=>({'X-CSRF-Token':'csrf'})};});
  let clarified=false; let revised=false; let preferenceSaved=false;
  const seen=[];
  await page.route('**/host/api/**',async route => {
    const request=route.request(); const path=new URL(request.url()).pathname.replace('/host/api',''); seen.push(path);
    let body=[];
    if(path==='/projects') body=[{project_id:'p',name:'Adaptive study'}];
    else if(path==='/projects/p/data-sources') body=[{upload_id:'u1',name:'Sites',kind:'vector',status:'ready'}];
    else if(path==='/analysis-runs' && request.method()==='POST') {
      expect(JSON.parse(request.postData()).inputs).toEqual({source:{upload_ref:'u1'}});
      expect(request.headers()['idempotency-key']).toBeTruthy();
      body={run_id:'r1',state:'queued',revision:0,conversation_id:'conv1',payload:{secret:'must-not-render'}};
    }
    else if(path==='/analysis-runs/r1') body=clarified ? {run_id:'r1',state:'partially_succeeded',revision:revised?4:3,conversation_id:'conv1',coverage:{analysis:'unknown'},payload:{secret:'must-not-render'}} : {run_id:'r1',state:'waiting_for_input',revision:2,conversation_id:'conv1',question:{question_id:'plan',text:'Specify a filter'},payload:{secret:'must-not-render'}};
    else if(path.startsWith('/analysis-runs/r1/events')) body={schema_version:1,events:[{sequence:1,state:'queued',revision:0}],next_cursor:1};
    else if(path==='/analysis-runs/r1/clarifications') {expect(JSON.parse(request.postData()).expected_revision).toBe(2); clarified=true; body={run_id:'r1',state:'running',revision:3};}
    else if(path==='/analysis-runs/r1/goal-revisions') {expect(JSON.parse(request.postData()).expected_revision).toBe(3); revised=true; body={run_id:'r1',state:'partially_succeeded',revision:4,conversation_id:'conv1'};}
    else if(path==='/analysis-runs/r1/result') body={run_id:'r1',run_state:'partially_succeeded',status:'partial_success',success:false,coverage:{analysis:'unknown'},warnings:['Requirement analysis remains unknown'],layers:[],artifacts:[]};
    else if(path==='/analysis-runs/conversations/conv1/preferences' && request.method()==='GET') body={preferences:{preferred_unit:'metric'}};
    else if(path==='/analysis-runs/conversations/preferences' && request.method()==='PUT') {preferenceSaved=true;body={saved:true};}
    else if(path==='/analysis-runs/conversations/conv1/preferences' && request.method()==='DELETE') body={deleted:true};
    await route.fulfill({json:body});
  });
  await page.goto('/');
  await page.locator('.cg-rail button:visible,.cg-mobile-nav button:visible').filter({hasText:'Analysis'}).first().click();
  await page.getByLabel('Input dataset').selectOption('u1');
  await page.getByLabel('What would you like to analyze?').fill('Find sites');
  await page.getByRole('button',{name:'Run analysis'}).click();
  await expect(page.getByText('More information needed')).toBeVisible();
  await expect(page.locator('body')).not.toContainText('must-not-render');
  await page.getByLabel('Your answer').fill('sites value > 10');
  await page.getByRole('button',{name:'Send answer'}).click();
  await expect(page.getByText('Requirement coverage')).toBeVisible();
  await expect(page.getByRole('tab',{name:'Summary'})).toBeVisible();
  await expect(page.getByRole('tab',{name:'Table'})).toBeVisible();
  await expect(page.getByRole('tab',{name:'Files'})).toBeVisible();
  await expect(page.getByText('Requirement analysis remains unknown')).toBeVisible();
  await page.getByText('Revise analysis goal').click();
  await page.getByLabel('Requirement').fill('Return locations within 500 metres');
  await page.getByLabel('Validated QuerySpec JSON').fill('{"schema_version":1}');
  await page.getByRole('button',{name:'Submit goal revision'}).click();
  await expect(page.getByText('Revision 4')).toBeVisible();
  await page.screenshot({path:`../docs/redesign-2026-12-14/production-${test.info().project.name}.png`,fullPage:true});
  await page.locator('.cg-top-right button').click();
  await expect(page.getByText('Conversation preferences')).toBeVisible();
  await page.getByRole('button',{name:'Save preferences'}).click();
  await expect.poll(() => preferenceSaved).toBe(true);
  if(test.info().project.name==='mobile') expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  expect(seen).toContain('/analysis-runs/r1/result');
});
