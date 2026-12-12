// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import OutputFilesPanel from './OutputFilesPanel';
import { configureApi } from '../api/client';
afterEach(() => {cleanup();vi.unstubAllGlobals();configureApi({baseUrl:'',onAuthError:null});});
it('downloads through authenticated transport and shows session failure in place', async () => {
  const fetch=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({request_id:'r',files:[{filename:'data.bin'}]})))
    .mockResolvedValueOnce(new Response('',{status:401}));
  vi.stubGlobal('fetch',fetch);
  render(<OutputFilesPanel response={{request_id:'r'}} />);
  await screen.findByText('data.bin');
  fireEvent.click(document.querySelector('.download-link'));
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  await screen.findByText(/session has expired/i);
  expect(screen.getByText('data.bin')).toBeTruthy();
});
it('renders the existing output panel in English', () => {
  render(<OutputFilesPanel response={null} />);
  expect(screen.getByRole('heading',{name:'Output files'})).toBeTruthy();
});
it('uses request-scoped download paths for manifest files rather than server filesystem paths',async ()=>{
  const {default:InspectorPanel}=await import('./InspectorPanel');
  const fetch=vi.fn(async()=>new Response('',{status:401}));vi.stubGlobal('fetch',fetch);
  render(<InspectorPanel response={{status:'success',request_id:'r'}} outputManifest={{request_id:'r',files:[{filename:'binary.tif',path:'/private/runtime/outputs/r/binary.tif'}]}} />);
  fireEvent.click(screen.getByRole('button',{name:/Outputs/}));
  fireEvent.click(screen.getByText('Download output'));
  await waitFor(()=>expect(fetch).toHaveBeenCalledTimes(1));
  expect(fetch.mock.calls[0][0]).toBe('/requests/r/outputs/files/binary.tif');
});
