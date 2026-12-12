// Pure validator shared by Vite (build time) and the browser (runtime).
export function normalizeApiBase(value) {
  const base = String(value || '').replace(/\/+$/, '');
  if (base.includes('\\') || [...base].some(char => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)) throw new Error('Invalid API base URL.');
  const parsed = new URL(base || '/', 'http://localhost');
  if ((!base.startsWith('/') && base && !/^https?:\/\//.test(base)) || base.startsWith('//') || parsed.username || parsed.password || parsed.search || parsed.hash) throw new Error('Invalid API base URL.');
  return base;
}
