import { afterEach, expect, it, vi } from 'vitest';
import { submitAdaptiveRun, getAdaptiveRun, getAdaptiveEvents, getAdaptiveResult, answerAdaptiveQuestion, cancelAdaptiveRun, downloadAdaptiveArtifact, reviseAdaptiveGoal, pinAdaptiveRun, saveConversationPreferences, getConversationPreferences, deleteConversationPreferences } from './adaptive';
import { configureApi } from './transport';

afterEach(() => { vi.unstubAllGlobals(); configureApi({baseUrl:'',getHeaders:null,downloadSink:null}); });

it('submits only the 0.10.1 schema with cookie, CSRF and idempotency', async () => {
  const fetch = vi.fn(async () => new Response('{"run_id":"r1","state":"queued","revision":0}'));
  vi.stubGlobal('fetch', fetch);
  configureApi({baseUrl:'/gateway',getHeaders:()=>({'X-CSRF-Token':'token'})});
  await submitAdaptiveRun({query:'sites value > 10',inputs:{sites:{upload_ref:'u1'}},conversation_id:'conv_1',project_id:'ignored'}, 'key-1');
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe('/gateway/analysis-runs');
  expect(JSON.parse(options.body)).toEqual({query:'sites value > 10',inputs:{sites:{upload_ref:'u1'}},conversation_id:'conv_1'});
  expect(new Headers(options.headers).get('Idempotency-Key')).toBe('key-1');
  expect(new Headers(options.headers).get('X-CSRF-Token')).toBe('token');
  expect(options.credentials).toBe('include');
});

it('accepts a versioned event page and performs explicit scoped actions', async () => {
  const fetch = vi.fn(async () => new Response('{"schema_version":1,"events":[{"sequence":7}],"next_cursor":7}'));
  vi.stubGlobal('fetch', fetch);
  expect(await getAdaptiveEvents('r1',4)).toMatchObject({schema_version:1,next_cursor:7});
  await reviseAdaptiveGoal('r1',{expected_revision:3,requirements:[{requirement_id:'a',text:'Find sites',mandatory:true,constraints:{}}],query_spec:{operations:[]}});
  await pinAdaptiveRun('r1',true);
  await saveConversationPreferences({conversation_id:'conv_1',preferences:{preferred_unit:'meters'},opt_out:false});
  await getConversationPreferences('conv_1');
  await deleteConversationPreferences('conv_1');
  expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/analysis-runs/r1/events?after=4&limit=100','/analysis-runs/r1/goal-revisions','/analysis-runs/r1/pin','/analysis-runs/conversations/preferences','/analysis-runs/conversations/conv_1/preferences','/analysis-runs/conversations/conv_1/preferences']);
  expect(fetch.mock.calls[2][1].method).toBe('PUT');
  expect(fetch.mock.calls[5][1].method).toBe('DELETE');
});

it('observes, clarifies and cancels without retry', async () => {
  const fetch = vi.fn(async () => new Response('{}'));
  vi.stubGlobal('fetch', fetch);
  await getAdaptiveRun('r1'); await getAdaptiveEvents('r1', 4); await getAdaptiveResult('r1');
  await answerAdaptiveQuestion('r1', {question_id:'plan',expected_revision:2,answer:{text:'sites value > 10'}});
  await cancelAdaptiveRun('r1');
  expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/analysis-runs/r1','/analysis-runs/r1/events?after=4&limit=100','/analysis-runs/r1/result','/analysis-runs/r1/clarifications','/analysis-runs/r1/cancellation']);
  expect(JSON.parse(fetch.mock.calls[3][1].body).expected_revision).toBe(2);
  expect(fetch.mock.calls[4][1].method).toBe('POST');
});

it('rejects unsafe IDs and arbitrary download paths before network', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch',fetch);
  expect(() => getAdaptiveRun('../other')).toThrow();
  expect(() => downloadAdaptiveArtifact('r1','../secret')).toThrow();
  expect(fetch).not.toHaveBeenCalled();
});
