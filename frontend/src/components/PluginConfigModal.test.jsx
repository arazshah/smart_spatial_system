// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import PluginConfigModal from './PluginConfigModal';
import { configureApi } from '../api/client';
afterEach(()=>{cleanup();vi.unstubAllGlobals();configureApi({policy:{}});});
it.each([{editable:false,policy:{}},{editable:true,policy:{'plugins.config.write':false}}])('keeps config panel but blocks forbidden writes: %o',async ({editable,policy})=>{
 configureApi({policy});
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({editable,raw_yaml:'default_distance: 100\n'}))));
 render(<PluginConfigModal pluginId="buffer_analysis" onClose={()=>{}}/>);
 await waitFor(()=>expect(screen.getByText('Save Config').disabled).toBe(true));
 await screen.findByText(/managed by the server|host policy/i);
});
