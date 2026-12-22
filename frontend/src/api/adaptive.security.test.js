import { afterEach, expect, it, vi } from 'vitest';
import { configureApi, downloadArtifact } from './transport';
import { submitAdaptiveRun } from './adaptive';

afterEach(() => { vi.unstubAllGlobals(); configureApi({baseUrl:'',getHeaders:null,onAuthError:null,downloadSink:null,maxBlobBytes:64*1024*1024}); });

it.each([
  '/analysis-runs/r1/artifacts/%2e%2e',
  '/analysis-runs/r1/artifacts/%2fadmin',
  '/analysis-runs/r1/result',
  '/analysis-runs/r1/artifacts/a?next=/admin',
  'https://evil.example/analysis-runs/r1/artifacts/a',
])('rejects unsafe adaptive artifact location before network: %s', async path => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  await expect(downloadArtifact(path)).rejects.toThrow();
  expect(fetch).not.toHaveBeenCalled();
});

it('uses the host download sink and same origin session for adaptive artifact', async () => {
  const sink = vi.fn(async ({response}) => response.text());
  const fetch = vi.fn(async () => new Response('{"type":"FeatureCollection","features":[]}'));
  vi.stubGlobal('fetch', fetch);
  configureApi({baseUrl:'/gateway',getHeaders:()=>({'X-CSRF-Token':'session-token'}),downloadSink:sink});
  await downloadArtifact('/analysis-runs/r1/artifacts/art_123');
  expect(fetch.mock.calls[0][0]).toBe('/gateway/analysis-runs/r1/artifacts/art_123');
  expect(fetch.mock.calls[0][1].credentials).toBe('include');
  expect(fetch.mock.calls[0][1].redirect).toBe('error');
  expect(sink).toHaveBeenCalledTimes(1);
});

it('never sends a browser service key even if a host header hook supplies one', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  configureApi({getHeaders:()=>({'X-API-Key':'forbidden'})});
  await expect(submitAdaptiveRun({query:'sites value > 10',inputs:{sites:{upload_ref:'u1'}}},'safe-key')).rejects.toThrow(/Service keys/);
  expect(fetch).not.toHaveBeenCalled();
});
