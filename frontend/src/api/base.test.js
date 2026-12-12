import { afterEach, expect, it, vi } from 'vitest';
import { configureApi } from './client';
afterEach(()=>{vi.unstubAllEnvs();vi.resetModules();configureApi({baseUrl:''});});
it.each(['https://user:credential@example.com/api','/api?token=credential','/\\external.example','/api\nheader'])('rejects unsafe runtime base %s',baseUrl=>{
 expect(()=>configureApi({baseUrl})).toThrow();
});
it('validates the initial build environment base even without a host override',async ()=>{
 vi.stubEnv('VITE_API_BASE_URL','/api?token=credential');vi.resetModules();
 await expect(import('./transport')).rejects.toThrow();
});
