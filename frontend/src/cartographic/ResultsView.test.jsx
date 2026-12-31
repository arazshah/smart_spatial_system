// @vitest-environment jsdom
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import ResultsView from './ResultsView';

it('labels partial results clearly and exposes summary, table, and file views', () => {
  render(<ResultsView adaptive={{available:true,run:{run_id:'r1',state:'partially_succeeded',revision:4},busy:false,observing:false,refresh:vi.fn(),stopObserving:vi.fn(),cancel:vi.fn(),error:null}} output={{run_state:'partially_succeeded',answer:'Candidate locations',coverage:{distance:'satisfied'},layers:[{id:'layer-1'}],outputs:{tables:[{name:'Sites',row_count:12}]},artifacts:[{id:'artifact-1',title:'Sites.geojson'}]}} manifest={null} mapLayers={[{id:'layer-1'}]} onMap={vi.fn()} onDownloadAdaptive={vi.fn(() => Promise.resolve())} onDownloadLegacy={vi.fn(() => Promise.resolve())} onPin={vi.fn()} pinned={false} onNotice={vi.fn()}/>);
  expect(screen.getAllByText('Partial result').length).toBeGreaterThan(0);
  expect(screen.getByText('Candidate locations')).toBeTruthy();
  expect(screen.getByText('Requirement coverage')).toBeTruthy();
  expect(screen.getByText('Spatial products')).toBeTruthy();
  fireEvent.click(screen.getByRole('tab',{name:'Table'}));
  expect(screen.getByText('Sites')).toBeTruthy();
  fireEvent.click(screen.getByRole('tab',{name:'Files'}));
  expect(screen.getByText('Sites.geojson')).toBeTruthy();
});
