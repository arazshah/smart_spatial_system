import process from 'node:process';
import { expect, it } from 'vitest';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
it('refuses to build a browser bundle with a service key and never prints it', () => {
  const marker = 'service-secret-build-test-marker';
  const result = spawnSync('npm',['run','build'], {cwd:fileURLToPath(new URL('../..',import.meta.url)), env:{...process.env,VITE_API_KEY:marker},encoding:'utf8'});
  expect(result.status).not.toBe(0);
  expect(result.stdout+result.stderr).not.toContain(marker);
});
it.each(['https://user:credential-marker@example.com/api', '//example.com/api', '/api\\private'])('rejects unsafe build-time API base %s without printing credentials', base => {
  const result = spawnSync('npm',['run','build'], {cwd:fileURLToPath(new URL('../..',import.meta.url)), env:{...process.env,VITE_API_BASE_URL:base},encoding:'utf8'});
  expect(result.status).not.toBe(0);
  expect(result.stdout+result.stderr).not.toContain('credential-marker');
});
