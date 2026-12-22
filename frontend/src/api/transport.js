import { normalizeApiBase } from './baseUrl';
// The host supplies session/CSRF headers, never a shared backend service key.
const initial = globalThis.__SMART_SPATIAL_HOST__ || {};
const config = { baseUrl: normalizeApiBase(import.meta.env.VITE_API_BASE_URL || ''), getHeaders: null,
  onAuthError: null, policy: {}, downloadSink: null, maxBlobBytes: 64 * 1024 * 1024 };
export let API_BASE_URL = config.baseUrl;

export class ApiError extends Error {
  constructor(message, status, path, detail = null) {
    super(message); this.name = 'ApiError'; this.status = status; this.path = path; this.detail = detail;
  }
}
export function configureApi(options = {}) {
  if (options.baseUrl !== undefined) {
    const base = normalizeApiBase(options.baseUrl);
    config.baseUrl = base; API_BASE_URL = base;
  }
  for (const key of ['getHeaders', 'onAuthError', 'policy', 'downloadSink', 'maxBlobBytes']) {
    if (options[key] !== undefined) config[key] = options[key];
  }
  if (!Number.isSafeInteger(config.maxBlobBytes) || config.maxBlobBytes < 1) throw new Error('Invalid download memory limit.');
}
configureApi(initial);
export function hostAllows(action) { return config.policy?.[action] !== false; }
export function isAuthError(error) { return error?.status === 401 || error?.status === 403; }

async function checkResponse(response, path) {
  if (response.ok) return response;
  // Upstream HTML, stack traces and arbitrary detail objects are not UI messages.
  const message = response.status === 401 ? 'Your session has expired. Sign in through the host to continue.' :
    response.status === 403 ? 'You do not have permission to perform this action.' : `Request failed with status ${response.status}.`;
  const error = new ApiError(message, response.status, path);
  if (isAuthError(error)) {
    try { await config.onAuthError?.({status:response.status,path,error}); } catch { /* retain the original failure */ }
  }
  throw error;
}
export async function request(path, options = {}, responseType = 'json') {
  if (!path.startsWith('/') || path.startsWith('//') || path.includes('\\')) throw new Error('Invalid API path.');
  const method = options.method || 'GET';
  const headers = new Headers(options.headers);
  const supplied = new Headers(await config.getHeaders?.({method,path}));
  supplied.forEach((value,key) => headers.set(key,value));
  if (headers.has('X-API-Key')) throw new Error('Service keys must remain on the gateway.');
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type','application/json');
  const response = await fetch(`${config.baseUrl}${path}`, {...options,method,headers,credentials:'include',redirect:'error'});
  await checkResponse(response,path);
  if (responseType === 'response') return response;
  if (response.status === 204) return null;
  const text = await response.text();
  try { return text ? JSON.parse(text) : null; }
  catch { throw new ApiError('The server returned an invalid response.',response.status,path); }
}

function artifactPath(value) {
  let path = String(value || '');
  if (/^https?:\/\//.test(path)) {
    const base = new URL(config.baseUrl || '/',globalThis.location?.origin || 'http://localhost');
    const url = new URL(path);
    if (url.origin !== base.origin || url.username || url.password || url.search || url.hash) throw new Error('Untrusted artifact URL.');
    const prefix = base.pathname.replace(/\/$/,'');
    if (!url.pathname.startsWith(`${prefix}/`)) throw new Error('Untrusted artifact URL.');
    path = url.pathname.slice(prefix.length);
  } else if (config.baseUrl.startsWith('/') && config.baseUrl && path.startsWith(`${config.baseUrl}/`)) {
    path = path.slice(config.baseUrl.length);
  }
  if (!/^\/(requests\/[^/]+\/(outputs\/files|documents)\/[^/]+|uploads\/[^/]+\/file|analysis-runs\/[^/]+\/artifacts\/[^/]+)$/.test(path)) throw new Error('Invalid artifact path.');
  for (const part of path.split('/').slice(1)) {
    const decoded = decodeURIComponent(part);
    if (decoded === '.' || decoded === '..' || /[\\/?#]/.test(decoded) || [...decoded].some(char => char.charCodeAt(0) < 32)) throw new Error('Invalid artifact path.');
  }
  return path;
}
export async function downloadArtifact(value, options = {}) {
  const path = artifactPath(value);
  const response = await request(path, {signal:options.signal}, 'response');
  const filename = decodeURIComponent(path.split('/').at(-1));
  if (config.downloadSink) return config.downloadSink({response, filename, signal:options.signal});
  const limit = config.maxBlobBytes;
  if (Number(response.headers.get('Content-Length')) > limit) {
    await response.body?.cancel(); throw new Error('File exceeds the browser download memory limit. Use the host streaming download.');
  }
  const reader = response.body?.getReader();
  const chunks = []; let size = 0;
  if (reader) {
    try {
      while (true) {
        const {done,value} = await reader.read(); if (done) break;
        size += value.byteLength;
        if (size > limit) throw new Error('File exceeds the browser download memory limit. Use the host streaming download.');
        chunks.push(value);
      }
    } catch (error) { await reader.cancel().catch(() => {}); throw error; }
    finally { reader.releaseLock(); }
  }
  // Always download. Never execute generated HTML as a same-origin preview.
  const blob = new Blob(chunks, {type:'application/octet-stream'});
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename;
  document.body.append(anchor); anchor.click(); anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
