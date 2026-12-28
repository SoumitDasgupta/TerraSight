import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  CircleMarker,
  MapContainer,
  ScaleControl,
  TileLayer,
  Tooltip,
  useMap,
  useMapEvents,
} from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { Crosshair, MapPin } from 'lucide-react'
import AoiDrawControl from './AoiDrawControl'
import SwipeCompareOverlay from './SwipeCompareOverlay'
import { BASEMAPS, RESULT_LAYERS } from '../layers'

const INITIAL_CENTER = [23.2599, 77.4126]
const INITIAL_ZOOM = 12

const SAMPLE_COLORS = {
  built_up: '#00e5ff',
  bare_soil: '#f59e0b',
  vegetation: '#22c55e',
  water: '#1d7fe0',
}

function FitBounds({ bounds }) {
  const map = useMap()
  useEffect(() => {
    if (bounds) map.fitBounds(bounds, { padding: [36, 36] })
  }, [map, bounds])
  return null
}

function MapInteractionBridge({ mapMode, onCursorMove, onZoomChange, onMapClick }) {
  const map = useMapEvents({
    mousemove(e) {
      onCursorMove({ lat: e.latlng.lat, lon: e.latlng.lng })
    },
    zoomend() {
      onZoomChange(map.getZoom())
    },
    click(e) {
      if (mapMode === 'probe' || mapMode === 'sample') {
        onMapClick({ lat: e.latlng.lat, lon: e.latlng.lng })
      }
    },
  })

  useEffect(() => {
    onZoomChange(map.getZoom())
  }, [map, onZoomChange])

  useEffect(() => {
    const container = map.getContainer()
    container.style.cursor = mapMode === 'probe' || mapMode === 'sample' ? 'crosshair' : ''
    return () => {
      container.style.cursor = ''
    }
  }, [map, mapMode])

  return null
}

function ResultTileLayer({ layerKey, url, zIndex, opacity, onLoadingChange }) {
  useEffect(() => () => onLoadingChange(layerKey, false), [layerKey, onLoadingChange])

  const handlers = useMemo(
    () => ({
      loading: () => onLoadingChange(layerKey, true),
      load: () => onLoadingChange(layerKey, false),
    }),
    [layerKey, onLoadingChange]
  )

  return <TileLayer url={url} zIndex={zIndex} opacity={opacity} eventHandlers={handlers} />
}

export default function MapView({
  aoi,
  aoiKm2,
  onAoiChange,
  tiles,
  periods,
  visibleLayers,
  layerOpacities,
  basemapId,
  fitBounds,
  mapMode,
  probePoint,
  samplePoints,
  onMapClick,
  onTilesLoadingChange,
}) {
  const pending = useRef(new Set())
  const reported = useRef(false)
  const [cursor, setCursor] = useState({ lat: INITIAL_CENTER[0], lon: INITIAL_CENTER[1] })
  const [zoom, setZoom] = useState(INITIAL_ZOOM)
  const [swipeLeftKey, setSwipeLeftKey] = useState('period1_rgb')
  const [swipeRightKey, setSwipeRightKey] = useState('period2_rgb')

  const handleLayerLoading = useCallback(
    (key, isLoading) => {
      if (isLoading) pending.current.add(key)
      else pending.current.delete(key)

      const loading = pending.current.size > 0
      if (loading !== reported.current) {
        reported.current = loading
        onTilesLoadingChange?.(loading)
      }
    },
    [onTilesLoadingChange]
  )

  const basemap = BASEMAPS.find((b) => b.id === basemapId) || BASEMAPS[0]

  return (
    <div className="map-wrapper">
      <MapContainer
        center={INITIAL_CENTER}
        zoom={INITIAL_ZOOM}
        zoomControl={false}
        className="map"
      >
        <TileLayer
          key={basemap.id}
          url={basemap.url}
          attribution={basemap.attribution}
          maxZoom={basemap.maxZoom}
          zIndex={100}
        />

        {mapMode !== 'swipe' &&
          tiles &&
          RESULT_LAYERS.filter(({ key }) => visibleLayers[key] && tiles[key]).map(
            ({ key, zIndex, defaultOpacity }) => (
              <ResultTileLayer
                key={key}
                layerKey={key}
                url={tiles[key]}
                zIndex={zIndex}
                opacity={layerOpacities?.[key] ?? defaultOpacity}
                onLoadingChange={handleLayerLoading}
              />
            )
          )}

        {mapMode === 'swipe' && tiles && (
          <SwipeCompareOverlay
            tiles={tiles}
            periods={periods}
            leftKey={swipeLeftKey}
            rightKey={swipeRightKey}
            onChangeLeft={setSwipeLeftKey}
            onChangeRight={setSwipeRightKey}
          />
        )}

        {probePoint && (
          <CircleMarker
            center={[probePoint.lat, probePoint.lon]}
            radius={7}
            pathOptions={{
              color: '#ffffff',
              weight: 2,
              fillColor: '#00e5ff',
              fillOpacity: 0.9,
            }}
          >
            <Tooltip permanent direction="top" offset={[0, -8]} className="probe-tooltip">
              Spectral Probe ({probePoint.lat.toFixed(4)}, {probePoint.lon.toFixed(4)})
            </Tooltip>
          </CircleMarker>
        )}

        {samplePoints?.map((pt, idx) => (
          <CircleMarker
            key={`${pt.lat}-${pt.lon}-${idx}`}
            center={[pt.lat, pt.lon]}
            radius={5.5}
            pathOptions={{
              color: '#070d10',
              weight: 1.5,
              fillColor: SAMPLE_COLORS[pt.label] || '#e6ece9',
              fillOpacity: 0.95,
            }}
          >
            <Tooltip direction="top" offset={[0, -6]}>
              {pt.name || pt.label} ({pt.label.replace('_', ' ')})
            </Tooltip>
          </CircleMarker>
        ))}

        <AoiDrawControl aoi={aoi} onAoiChange={onAoiChange} />
        <FitBounds bounds={fitBounds} />
        <ScaleControl position="bottomright" imperial={false} />
        <MapInteractionBridge
          mapMode={mapMode}
          onCursorMove={setCursor}
          onZoomChange={setZoom}
          onMapClick={onMapClick}
        />
      </MapContainer>

      {(mapMode === 'probe' || mapMode === 'sample') && (
        <div className="map-mode-banner">
          {mapMode === 'probe' ? (
            <>
              <Crosshair size={14} />
              <span>Probe mode active — click anywhere inside the AOI to sample Sentinel-2 spectra</span>
            </>
          ) : (
            <>
              <MapPin size={14} />
              <span>Sample mode active — click map to add labeled ground-truth points</span>
            </>
          )}
        </div>
      )}

      <div className="map-hud">
        <span className="hud-item num">
          {cursor.lat.toFixed(4)}° N, {cursor.lon.toFixed(4)}° E
        </span>
        <span className="hud-sep" />
        <span className={`hud-item num ${zoom >= 14 ? 'hud-item--ok' : 'hud-item--dim'}`}>
          z{zoom.toFixed(1)} · {zoom >= 14 ? '10m px resolved' : 'Zoom 14+ for 10m px'}
        </span>
        {aoiKm2 > 0 && (
          <>
            <span className="hud-sep" />
            <span className="hud-item num">AOI {aoiKm2.toLocaleString()} km²</span>
          </>
        )}
      </div>
    </div>
  )
}
