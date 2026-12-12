// @vitest-environment jsdom
import { cleanup,render,screen } from '@testing-library/react';
import { afterEach,expect,it,vi } from 'vitest';
import PluginManagerPanel from './PluginManagerPanel';
import { configureApi } from '../api/client';
afterEach(()=>{cleanup();vi.unstubAllGlobals();configureApi({policy:{}});});
it('retains plugin inventory when optional runtime access is forbidden',async()=>{
 configureApi({policy:{'runtime.read':false,'plugins.write':false}});
 vi.stubGlobal('fetch',vi.fn(async path=>String(path).endsWith('/plugins')?new Response(JSON.stringify([{plugin_id:'buffer_analysis',enabled:true,capabilities:[]}])):new Response('',{status:403})));
 render(<PluginManagerPanel/>);
 await screen.findByText('buffer_analysis');
 expect(screen.getByText('Disable').disabled).toBe(true);
});
