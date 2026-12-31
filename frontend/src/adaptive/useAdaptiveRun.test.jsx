// @vitest-environment jsdom
import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useAdaptiveRun } from './useAdaptiveRun';
import * as api from '../api/adaptive';

vi.mock('../api/adaptive', () => ({ submitAdaptiveRun:vi.fn(), getAdaptiveRun:vi.fn(), getAdaptiveEvents:vi.fn(), getAdaptiveResult:vi.fn(), answerAdaptiveQuestion:vi.fn(), cancelAdaptiveRun:vi.fn() }));
afterEach(() => vi.clearAllMocks());

it('requires explicit capability and valid upload references', async () => {
  const {result} = renderHook(() => useAdaptiveRun({adaptiveRuns:false}));
  await expect(result.current.submit({query:'x',inputs:{sites:{upload_ref:'u1'}}},'key')).rejects.toThrow(/unavailable/i);
  expect(api.submitAdaptiveRun).not.toHaveBeenCalled();
});

it('projects private detail away and loads accepted partial result', async () => {
  api.submitAdaptiveRun.mockResolvedValue({run_id:'r1',state:'queued',revision:0,payload:{secret:'x'}});
  api.getAdaptiveRun.mockResolvedValue({run_id:'r1',state:'partially_succeeded',revision:3,coverage:{analysis:'unknown'},payload:{secret:'x'},accepted:{private:'x'}});
  api.getAdaptiveEvents.mockResolvedValue({schema_version:1,events:[{sequence:1,state:'queued',revision:0}],next_cursor:1});
  api.getAdaptiveResult.mockResolvedValue({run_state:'partially_succeeded',status:'partial_success',success:false,coverage:{analysis:'unknown'},layers:[],artifacts:[],outputs:{},warnings:['Requirement analysis: unknown']});
  const {result} = renderHook(() => useAdaptiveRun({adaptiveRuns:true}));
  await act(async () => { await result.current.submit({query:'sites value > 10',inputs:{sites:{upload_ref:'u1'}}},'key-1'); });
  await waitFor(() => expect(result.current.result?.status).toBe('partial_success'));
  expect(result.current.run).not.toHaveProperty('payload');
  expect(result.current.run).not.toHaveProperty('accepted');
  expect(result.current.events).toHaveLength(1);
});

it('answers only the current question and revision', async () => {
  api.submitAdaptiveRun.mockResolvedValue({run_id:'r1',state:'waiting_for_input',revision:2,question:{question_id:'plan',text:'Specify a filter'}});
  api.getAdaptiveRun.mockResolvedValue({run_id:'r1',state:'waiting_for_input',revision:2,question:{question_id:'plan',text:'Specify a filter'}});
  api.getAdaptiveEvents.mockResolvedValue({schema_version:1,events:[],next_cursor:0});
  api.answerAdaptiveQuestion.mockResolvedValue({run_id:'r1',state:'queued',revision:3});
  const {result} = renderHook(() => useAdaptiveRun({adaptiveRuns:true}));
  await act(async () => { await result.current.submit({query:'filter sites',inputs:{sites:{upload_ref:'u1'}}},'key'); });
  await act(async () => { await result.current.answer('sites value > 10'); });
  expect(api.answerAdaptiveQuestion).toHaveBeenCalledWith('r1',{question_id:'plan',expected_revision:2,answer:{text:'sites value > 10'}});
});
