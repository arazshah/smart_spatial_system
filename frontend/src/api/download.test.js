import { afterEach, expect, it, vi } from 'vitest';
import * as api from './client';
afterEach(() => {vi.unstubAllGlobals(); api.configureApi?.({baseUrl:'',getHeaders:null,onAuthError:null,downloadSink:null,maxBlobBytes:1024*1024});});
it('downloads binary bytes under the same auth and streams to host sink', async () => {
  expect(api.downloadOutputFile).toBeTypeOf('function');
  const data = new Uint8Array(2*1024*1024).fill(173);
  const fetch = vi.fn(async () => new Response(data));
  vi.stubGlobal('fetch', fetch);
  let received;
  api.configureApi({baseUrl:'/api',getHeaders:()=>({'X-CSRF-Token':'csrf'}), downloadSink:async ({response}) => {received = new Uint8Array(await response.arrayBuffer());}});
  await api.downloadOutputFile('r','raster.tif');
  expect(received).toEqual(data);
  expect(fetch.mock.calls[0][1].credentials).toBe('include');
  expect(fetch.mock.calls[0][1].redirect).toBe('error');
  expect(new Headers(fetch.mock.calls[0][1].headers).get('X-CSRF-Token')).toBe('csrf');
});
it('limits fallback memory even without Content-Length', async () => {
  expect(api.configureApi).toBeTypeOf('function');
  api.configureApi({maxBlobBytes:8});
  vi.stubGlobal('fetch',vi.fn(async () => new Response(new Uint8Array(9))));
  await expect(api.downloadOutputFile('r','large.bin')).rejects.toThrow(/limit/i);
});
it.each(['https://evil.example/requests/r/documents/x.html','//evil.example/x','data:text/html,test','/settings/runtime','/requests/r/../weights'])('rejects untrusted file URL %s before fetch', async path => {
  expect(api.downloadArtifact).toBeTypeOf('function');
  const fetch = vi.fn(); vi.stubGlobal('fetch',fetch);
  await expect(api.downloadArtifact(path)).rejects.toThrow();
  expect(fetch).not.toHaveBeenCalled();
});
it('preserves file auth errors and never calls sink on error', async () => {
  expect(api.configureApi).toBeTypeOf('function');
  const sink = vi.fn(); const auth = vi.fn();
  api.configureApi({downloadSink:sink,onAuthError:auth});
  vi.stubGlobal('fetch',vi.fn(async () => new Response('',{status:401})));
  await expect(api.downloadDocument('r','x.pdf')).rejects.toMatchObject({status:401});
  expect(sink).not.toHaveBeenCalled(); expect(auth).toHaveBeenCalledTimes(1);
});
