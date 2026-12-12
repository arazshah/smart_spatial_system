import { afterEach, describe, expect, it, vi } from 'vitest';
import * as api from './client';

const calls = [
  ['getHealth', []], ['getRuntimeSettings', []], ['listPlugins', []],
  ['getPlugin', ['p']], ['updatePluginState', ['p', false]], ['runQuery', [{query:'x',inputs:{}}]],
  ['submitFeedback', [{request_id:'r',rating:'correct'}]], ['listRequests', []], ['getRequest',['r']],
  ['getMapLayers',['r']], ['getOutputManifest',['r']], ['listOutputFiles',['r']],
  ['getWeights',[]], ['saveWeights',[]], ['reloadWeights',[]],
  ['uploadRaster',[new Blob(['abc']), 'p']], ['uploadVector',[new Blob(['abc']), 'p']],
  ['uploadFileByKind',['vector',new Blob(['abc']),'p']], ['listUploads',[]],
  ['createProject',[{name:'project'}]], ['listProjects',[]], ['getProject',['p']],
  ['listProjectDataSources',['p']], ['getDataSource',['u']], ['previewDataSource',['u']],
  ['updateDataSource',['u',{name:'changed'}]], ['deleteDataSource',['u']],
  ['registerPostGISSource',[{}]], ['registerWFSSource',[{}]], ['registerURLSource',[{}]],
  ['listConnectors',[]], ['registerCSVTableSource',[{}]], ['registerWMSSource',[{}]],
  ['getPluginConfig',['p']], ['updatePluginConfig',['p',{parsed:{}}]],
];
afterEach(() => { vi.unstubAllGlobals(); api.configureApi?.({baseUrl:'',getHeaders:null,onAuthError:null,downloadSink:null,policy:{}}); });

describe('one authenticated transport for every client function', () => {
  it.each(calls)('%s uses session credentials', async (name,args) => {
    const fetch = vi.fn(async () => new Response('{}', {headers:{'Content-Type':'application/json'}}));
    vi.stubGlobal('fetch', fetch);
    await api[name](...args);
    const [url, options] = fetch.mock.calls[0];
    expect(options.credentials).toBe('include');
    expect(String(url)).not.toContain('api_key');
    if (options.body instanceof FormData) expect(new Headers(options.headers).has('Content-Type')).toBe(false);
  });
  it('accepts a runtime relative gateway and async CSRF header hook', async () => {
    expect(api.configureApi).toBeTypeOf('function');
    const fetch = vi.fn(async () => new Response('{}'));
    vi.stubGlobal('fetch', fetch);
    api.configureApi({baseUrl:'/gateway/spatial/',getHeaders:async ({method}) => method==='PUT'?{'X-CSRF-Token':'session-csrf'}:{}});
    await api.updatePluginConfig('a/b',{parsed:{}});
    expect(fetch.mock.calls[0][0]).toBe('/gateway/spatial/plugins/a%2Fb/config');
    expect(new Headers(fetch.mock.calls[0][1].headers).get('X-CSRF-Token')).toBe('session-csrf');
  });
  it.each([401,403])('notifies host about %s without losing typed status or retrying', async status => {
    expect(api.configureApi).toBeTypeOf('function');
    const onAuthError = vi.fn(() => { throw new Error('host failed'); });
    const fetch = vi.fn(async () => new Response('<html>upstream failed</html>',{status}));
    vi.stubGlobal('fetch', fetch);
    api.configureApi({onAuthError});
    await expect(api.runQuery({query:'keep draft',inputs:{}})).rejects.toMatchObject({status});
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(onAuthError).toHaveBeenCalledWith(expect.objectContaining({status}));
  });
  it('keeps network failures and aborts visible', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new DOMException('Aborted','AbortError'); }));
    await expect(api.listProjects()).rejects.toMatchObject({name:'AbortError'});
  });
});
