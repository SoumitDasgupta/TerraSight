import { useCallback, useEffect, useRef, useState } from 'react'
import { TileLayer, useMap } from 'react-leaflet'
import { MoveHorizontal } from 'lucide-react'

const SWIPE_OPTIONS = [
  { key: 'period1_rgb', label: 'Satellite (Before)' },
  { key: 'period2_rgb', label: 'Satellite (After)' },
  { key: 'period1_amcbi', label: 'AMCBI Built-up (Before)' },
  { key: 'period2_amcbi', label: 'AMCBI Built-up (After)' },
  { key: 'gain', label: 'New Built-up (Gain)' },
  { key: 'ndbi_p2', label: 'NDBI Built-up (After)' },
  { key: 'water', label: 'Open Water (Before)' },
]

export default function SwipeCompareOverlay({ tiles, periods, leftKey, rightKey, onChangeLeft, onChangeRight }) {
  const map = useMap()
  const [fraction, setFraction] = useState(0.5)
  const [panesReady, setPanesReady] = useState(false)
  const draggingRef = useRef(false)

  const updateClip = useCallback(() => {
    const leftPane = map.getPane('swipeLeft')
    const rightPane = map.getPane('swipeRight')
    if (!leftPane || !rightPane) return
    const size = map.getSize()
    const splitX = Math.round(size.x * fraction)
    const nw = map.containerPointToLayerPoint([0, 0])
    const se = map.containerPointToLayerPoint([size.x, size.y])
    const clipX = nw.x + splitX
    leftPane.style.clip = `rect(${nw.y}px, ${clipX}px, ${se.y}px, ${nw.x}px)`
    rightPane.style.clip = `rect(${nw.y}px, ${se.x}px, ${se.y}px, ${clipX}px)`
  }, [map, fraction])

  useEffect(() => {
    if (!map.getPane('swipeLeft')) {
      const lp = map.createPane('swipeLeft')
      lp.style.zIndex = '260'
      lp.style.pointerEvents = 'none'
    }
    if (!map.getPane('swipeRight')) {
      const rp = map.createPane('swipeRight')
      rp.style.zIndex = '261'
      rp.style.pointerEvents = 'none'
    }
    setPanesReady(true)
    updateClip()

    map.on('move', updateClip)
    map.on('zoom', updateClip)
    map.on('resize', updateClip)
    return () => {
      map.off('move', updateClip)
      map.off('zoom', updateClip)
      map.off('resize', updateClip)
      const lp = map.getPane('swipeLeft')
      const rp = map.getPane('swipeRight')
      if (lp) lp.style.clip = ''
      if (rp) rp.style.clip = ''
    }
  }, [map, updateClip])

  useEffect(() => {
    updateClip()
  }, [fraction, updateClip])

  useEffect(() => {
    const onMove = (clientX) => {
      if (!draggingRef.current) return
      const rect = map.getContainer().getBoundingClientRect()
      const next = Math.min(0.95, Math.max(0.05, (clientX - rect.left) / rect.width))
      setFraction(next)
    }
    const onMouseMove = (e) => onMove(e.clientX)
    const onTouchMove = (e) => {
      if (e.touches[0]) onMove(e.touches[0].clientX)
    }
    const onUp = () => {
      draggingRef.current = false
      map.dragging.enable()
    }
    window.addEventListener('mousemove', onMouseMove)
    window.addEventListener('touchmove', onTouchMove)
    window.addEventListener('mouseup', onUp)
    window.addEventListener('touchend', onUp)
    return () => {
      window.removeEventListener('mousemove', onMouseMove)
      window.removeEventListener('touchmove', onTouchMove)
      window.removeEventListener('mouseup', onUp)
      window.removeEventListener('touchend', onUp)
    }
  }, [map])

  const available = SWIPE_OPTIONS.filter((opt) => Boolean(tiles?.[opt.key]))
  const formatOpt = (opt) => {
    if (opt.key.startsWith('period1') && periods?.period1?.year) {
      return opt.label.replace('Before', String(periods.period1.year))
    }
    if (opt.key.startsWith('period2') && periods?.period2?.year) {
      return opt.label.replace('After', String(periods.period2.year))
    }
    return opt.label
  }

  return (
    <>
      {panesReady && tiles?.[leftKey] && (
        <TileLayer key={`left-${leftKey}`} url={tiles[leftKey]} pane="swipeLeft" zIndex={260} />
      )}
      {panesReady && tiles?.[rightKey] && (
        <TileLayer key={`right-${rightKey}`} url={tiles[rightKey]} pane="swipeRight" zIndex={261} />
      )}

      <div
        className="swipe-divider"
        style={{ left: `${fraction * 100}%` }}
        role="slider"
        aria-label="Before and after split curtain position"
        aria-valuemin={5}
        aria-valuemax={95}
        aria-valuenow={Math.round(fraction * 100)}
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'ArrowLeft') setFraction((f) => Math.max(0.05, f - 0.03))
          if (e.key === 'ArrowRight') setFraction((f) => Math.min(0.95, f + 0.03))
        }}
        onMouseDown={(e) => {
          e.stopPropagation()
          draggingRef.current = true
          map.dragging.disable()
        }}
        onTouchStart={(e) => {
          e.stopPropagation()
          draggingRef.current = true
          map.dragging.disable()
        }}
      >
        <div className="swipe-handle">
          <MoveHorizontal size={15} />
        </div>
      </div>

      <div className="swipe-hud" onMouseDown={(e) => e.stopPropagation()}>
        <label className="swipe-select swipe-select--before">
          <span>Left</span>
          <select value={leftKey} onChange={(e) => onChangeLeft(e.target.value)}>
            {available.map((opt) => (
              <option key={opt.key} value={opt.key}>
                {formatOpt(opt)}
              </option>
            ))}
          </select>
        </label>
        <label className="swipe-select swipe-select--after">
          <span>Right</span>
          <select value={rightKey} onChange={(e) => onChangeRight(e.target.value)}>
            {available.map((opt) => (
              <option key={opt.key} value={opt.key}>
                {formatOpt(opt)}
              </option>
            ))}
          </select>
        </label>
      </div>
    </>
  )
}
