import { useEffect, useMemo, useState } from 'react';
import { GeoJSON, MapContainer, TileLayer, useMap } from 'react-leaflet';
import L from 'leaflet';

function FitLayers({layers}) {
  const map = useMap();
  useEffect(() => {
    const group = L.featureGroup(layers.map(item => L.geoJSON(item.geojson)));
    const bounds = group.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds,{padding:[28,28],maxZoom:16});
  },[layers,map]);
  return null;
}

export default function MapCanvas({layers = [], basemap, onSelect}) {
  const [visible,setVisible] = useState({});
  const valid = useMemo(() => layers.filter(item => {
    const raw = String(item?.crs || item?.geojson?.crs?.properties?.name || 'EPSG:4326').trim().toUpperCase();
    const supported = new Set(['EPSG:4326','URN:OGC:DEF:CRS:EPSG::4326','HTTP://WWW.OPENGIS.NET/DEF/CRS/EPSG/0/4326']);
    return item?.geojson?.type === 'FeatureCollection' && Array.isArray(item.geojson.features) && supported.has(raw);
  }), [layers]);
  const shown = valid.filter(item => visible[item.id] !== false);
  return <div className="cg-map-wrap">
    <MapContainer center={[20,0]} zoom={2} className="cg-map" zoomControl={false}>
      {basemap?.url && basemap?.attribution ? <TileLayer url={basemap.url} attribution={basemap.attribution} /> : null}
      {shown.map((item,index) => <GeoJSON key={`${item.id}-${index}`} data={item.geojson} style={{color:['#087f8c','#2962e8','#d79a2b'][index%3],weight:2,fillOpacity:.2}} eventHandlers={{click:event => onSelect?.(event.propagatedFrom?.feature || event.layer?.feature || null)}} />)}
      <FitLayers layers={shown} />
    </MapContainer>
    {!basemap?.url && <div className="cg-basemap-note">Basemap unavailable · project layers remain visible</div>}
    <div className="cg-layer-switch" aria-label="Map layers"><strong>Layers</strong>{valid.length ? valid.map(item => <label key={item.id}><input type="checkbox" checked={visible[item.id] !== false} onChange={event => setVisible(previous => ({...previous,[item.id]:event.target.checked}))}/><span>{item.name || item.id}</span></label>) : <p>No spatial layers to display.</p>}</div>
  </div>;
}
