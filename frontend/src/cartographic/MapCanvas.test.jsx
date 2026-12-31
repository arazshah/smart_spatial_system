// @vitest-environment jsdom
import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

vi.mock('react-leaflet', () => ({
  MapContainer:({children}) => <div>{children}</div>,
  GeoJSON:({data}) => <div data-testid="map-layer" data-type={data.type}/>,
  TileLayer:() => <div/>,
  useMap:() => ({fitBounds:vi.fn()}),
}));

import MapCanvas from './MapCanvas';

it('renders only exact supported EPSG:4326 GeoJSON layers', () => {
  const featureCollection = {type:'FeatureCollection',features:[]};
  render(<MapCanvas layers={[
    {id:'wgs84',crs:'EPSG:4326',geojson:featureCollection},
    {id:'wrong-crs',crs:'EPSG:43260',geojson:featureCollection},
    {id:'mercator',crs:'EPSG:3857',geojson:featureCollection},
    {id:'bad-shape',crs:'EPSG:4326',geojson:{type:'Point',coordinates:[0,0]}},
  ]}/>);
  expect(screen.getAllByTestId('map-layer')).toHaveLength(1);
  expect(screen.queryByText('No spatial layers to display.')).toBeNull();
});

it('shows a truthful empty state when all CRS values are unsupported', () => {
  render(<MapCanvas layers={[{id:'mercator',crs:'EPSG:3857',geojson:{type:'FeatureCollection',features:[]}}]}/>);
  expect(screen.getByText('No spatial layers to display.')).toBeTruthy();
});
