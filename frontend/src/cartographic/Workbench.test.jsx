// @vitest-environment jsdom
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import Workbench from './Workbench';
import * as api from '../api/client';

vi.mock('../api/client', () => ({listProjects:vi.fn(),listUploads:vi.fn(),listRequests:vi.fn(),listProjectDataSources:vi.fn(),createProject:vi.fn(),uploadFileByKind:vi.fn(),previewDataSource:vi.fn(),runQuery:vi.fn(),getMapLayers:vi.fn(),getOutputManifest:vi.fn(),getRequest:vi.fn(),downloadOutputFile:vi.fn()}));
vi.mock('./MapCanvas', () => ({default:() => <div data-testid="real-map" />}));
vi.mock('../adaptive/useAdaptiveRun', () => ({useAdaptiveRun:() => ({available:false,run:null,result:null,events:[],error:null,busy:false,submit:vi.fn(),answer:vi.fn(),cancel:vi.fn(),reset:vi.fn()})}));

afterEach(() => {cleanup(); vi.clearAllMocks();});

it('provides all primary routes with real empty states and English LTR', async () => {
  api.listProjects.mockResolvedValue([]); api.listUploads.mockResolvedValue([]); api.listRequests.mockResolvedValue([]);
  const {container} = render(<Workbench />);
  await waitFor(() => expect(screen.getByText('No projects yet')).toBeTruthy());
  expect(api.listRequests).not.toHaveBeenCalled();
  for (const route of ['Map','Projects','Data','Analysis','Results','History','Account']) expect(screen.getAllByRole('button',{name:route}).length).toBeGreaterThan(0);
  fireEvent.click(screen.getAllByRole('button',{name:'History'})[0]);
  expect(screen.getByText('Project history is unavailable')).toBeTruthy();
  fireEvent.click(screen.getAllByRole('button',{name:'Data'})[0]);
  expect(screen.getByText('No data in this project')).toBeTruthy();
  expect(container.firstChild.getAttribute('dir')).toBe('ltr');
});

it('uses an explicitly selected upload for legacy analysis', async () => {
  api.listProjects.mockResolvedValue([{project_id:'p1',name:'Study'}]);
  api.listProjectDataSources.mockResolvedValue([{upload_id:'u1',name:'Sites',kind:'vector',status:'ready'}]);
  api.listRequests.mockResolvedValue([]);
  api.runQuery.mockResolvedValue({request_id:'r1',answer:'Done'});
  api.getMapLayers.mockResolvedValue({layers:[]}); api.getOutputManifest.mockResolvedValue({files:[]});
  render(<Workbench />);
  await waitFor(() => expect(screen.getAllByText('Study').length).toBeGreaterThan(0));
  expect(api.listProjectDataSources).toHaveBeenCalledWith('p1');
  fireEvent.click(screen.getAllByRole('button',{name:'Analysis'})[0]);
  await waitFor(() => expect(screen.getByRole('option',{name:/Sites/})).toBeTruthy());
  fireEvent.change(screen.getByLabelText('Input dataset'),{target:{value:'u1'}});
  fireEvent.change(screen.getByLabelText('What would you like to analyze?'),{target:{value:'Find sites'}});
  fireEvent.click(screen.getByRole('button',{name:'Run analysis'}));
  await waitFor(() => expect(api.runQuery).toHaveBeenCalled());
  const payload = api.runQuery.mock.calls[0][0];
  expect(payload.inputs).toEqual({vector_ref:'u1'});
  expect(payload.band_map).toBeUndefined();
});
