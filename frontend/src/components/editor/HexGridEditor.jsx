import { useMemo, useState, useCallback, useEffect, useRef } from 'react'
import { hexToPixel, getHexPoints } from '../../utils/hex'
import { TERRAIN_COLORS } from '../../constants/terrain'
import NatoUnitSymbol from '../NatoUnitSymbol'
import './HexGridEditor.css'

const HEX_SIZE = 28
const ZOOM_MIN = 0.3
const ZOOM_MAX = 3

export default function HexGridEditor({ grid, selectedCellId, onCellClick, editMode, copyPending, pasteMode }) {
  const [zoomLevel, setZoomLevel] = useState(1)
  const [panX, setPanX] = useState(0)
  const [panY, setPanY] = useState(0)
  const [isDragging, setIsDragging] = useState(false)
  const [isTerrainPainting, setIsTerrainPainting] = useState(false)
  const lastMouseRef = useRef({ x: 0, y: 0 })
  const hasDraggedRef = useRef(false)

  const { cells, units, allPoints, viewBox, viewBoxParts } = useMemo(() => {
    if (!grid || !Array.isArray(grid) || grid.length === 0) {
      return { cells: {}, units: [], allPoints: [], viewBox: '0 0 400 400', viewBoxParts: null }
    }
    const height = grid.length
    const width = grid[0]?.length || 0
    const cells = {}
    const units = []
    const allPoints = []
    for (let row = 0; row < height; row++) {
      for (let col = 0; col < width; col++) {
        const cid = `${row},${col}`
        const cellData = grid[row]?.[col] || {}
        cells[cid] = { ...cellData, row, col }
        const cellUnits = cellData.units || []
        cellUnits.forEach((u) => {
          units.push({ ...u, cell_id: cid, cell: cid })
        })
        const { x, y } = hexToPixel(row, col, HEX_SIZE)
        allPoints.push({ x, y, cid, row, col })
      }
    }
    const pts = allPoints
    const minX = pts.length ? Math.min(...pts.map((p) => p.x - HEX_SIZE)) - 20 : 0
    const maxX = pts.length ? Math.max(...pts.map((p) => p.x + HEX_SIZE)) + 20 : 400
    const minY = pts.length ? Math.min(...pts.map((p) => p.y - HEX_SIZE)) - 20 : 0
    const maxY = pts.length ? Math.max(...pts.map((p) => p.y + HEX_SIZE)) + 20 : 400
    const vw = maxX - minX
    const vh = maxY - minY
    const vb = `${minX} ${minY} ${vw} ${vh}`
    return {
      cells,
      units,
      allPoints,
      viewBox: vb,
      viewBoxParts: { minX, minY, width: vw, height: vh },
    }
  }, [grid])

  const displayViewBox = useMemo(() => {
    if (!viewBoxParts) return viewBox
    const { minX, minY, width, height } = viewBoxParts
    const centerX = minX + width / 2
    const centerY = minY + height / 2
    const newW = width / zoomLevel
    const newH = height / zoomLevel
    const baseMinX = centerX - newW / 2
    const baseMinY = centerY - newH / 2
    return `${baseMinX - panX} ${baseMinY - panY} ${newW} ${newH}`
  }, [viewBoxParts, viewBox, zoomLevel, panX, panY])

  useEffect(() => {
    setPanX(0)
    setPanY(0)
  }, [grid?.length, grid?.[0]?.length])

  const wrapRef = useRef(null)
  const handleWheel = useCallback((e) => {
    e.preventDefault()
    const delta = e.deltaY > 0 ? -0.15 : 0.15
    setZoomLevel((z) => Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, z + delta)))
  }, [])

  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    el.addEventListener('wheel', handleWheel, { passive: false })
    return () => el.removeEventListener('wheel', handleWheel)
  }, [handleWheel, allPoints.length])

  const isPaintMode = editMode === 'terrain' || editMode === 'unit' || editMode === 'fill' || copyPending || pasteMode

  const handleMouseDown = useCallback((e) => {
    if (e.button !== 0) return
    e.preventDefault()
    setIsDragging(true)
    lastMouseRef.current = { x: e.clientX, y: e.clientY }
  }, [])

  const handleMouseMove = useCallback((e) => {
    if (!isDragging) return
    const dx = e.clientX - lastMouseRef.current.x
    const dy = e.clientY - lastMouseRef.current.y
    if (Math.abs(dx) > 2 || Math.abs(dy) > 2) hasDraggedRef.current = true
    lastMouseRef.current = { x: e.clientX, y: e.clientY }
    const el = wrapRef.current
    if (!el || !viewBoxParts) return
    const newW = viewBoxParts.width / zoomLevel
    const newH = viewBoxParts.height / zoomLevel
    const scaleX = newW / el.clientWidth
    const scaleY = newH / el.clientHeight
    setPanX((p) => p + dx * scaleX)
    setPanY((p) => p + dy * scaleY)
  }, [isDragging, viewBoxParts, zoomLevel])

  const handleMouseUp = useCallback(() => {
    setIsDragging(false)
    setTimeout(() => { hasDraggedRef.current = false }, 0)
  }, [])

  const handleCellClick = useCallback((cid) => {
    if (hasDraggedRef.current) return
    onCellClick && onCellClick(cid)
  }, [onCellClick])

  const handleCellMouseDown = useCallback((cid) => {
    if (editMode === 'terrain') {
      setIsTerrainPainting(true)
      onCellClick && onCellClick(cid)
    }
  }, [editMode, onCellClick])

  const handleCellMouseEnter = useCallback((cid) => {
    if (editMode === 'terrain' && isTerrainPainting) {
      onCellClick && onCellClick(cid)
    }
  }, [editMode, isTerrainPainting, onCellClick])

  useEffect(() => {
    if (!isDragging) return
    const onMove = (e) => handleMouseMove(e)
    const onUp = () => handleMouseUp()
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [isDragging, handleMouseMove, handleMouseUp])

  useEffect(() => {
    if (!isTerrainPainting) return
    const onUp = () => setIsTerrainPainting(false)
    window.addEventListener('mouseup', onUp)
    return () => window.removeEventListener('mouseup', onUp)
  }, [isTerrainPainting])

  const unitsByCell = useMemo(() => {
    const map = {}
    units.forEach((u) => {
      const cid = u.cell_id || u.cell
      if (cid) {
        if (!map[cid]) map[cid] = []
        map[cid].push(u)
      }
    })
    return map
  }, [units])

  if (allPoints.length === 0) {
    return <div className="hex-grid-editor-empty">请先生成战场网格</div>
  }

  return (
    <div
      ref={wrapRef}
      className={`hex-grid-editor-wrap ${isDragging ? 'dragging' : ''}`}
      onMouseDown={handleMouseDown}
      onMouseLeave={handleMouseUp}
    >
      <svg
        className="hex-grid-editor-svg"
        viewBox={displayViewBox}
        preserveAspectRatio="xMidYMid meet"
      >
        {allPoints.map(({ x, y, cid }) => {
          const pts = getHexPoints(x, y, HEX_SIZE)
          const pathD = pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ') + ' Z'
          const cellData = cells[cid] || {}
          const terrain = cellData.terrain || 'plain'
          const baseFill = TERRAIN_COLORS[terrain] || '#0f3460'
          const isScore = !!cellData.score_point
          const isSelected = selectedCellId === cid
          const pathFill = isSelected ? '#4a6fa5' : baseFill
          const strokeColor = isSelected ? '#4ecdc4' : isScore ? '#e94560' : '#16213e'
          const strokeW = isSelected ? 3 : isScore ? 2 : 1
          const cellUnits = unitsByCell[cid] || []

          return (
            <g
              key={cid}
              data-cell-id={cid}
              onClick={() => handleCellClick(cid)}
              onMouseDown={isPaintMode ? (e) => { e.stopPropagation(); if (editMode === 'terrain') handleCellMouseDown(cid); } : undefined}
              onMouseEnter={editMode === 'terrain' && isTerrainPainting ? () => handleCellMouseEnter(cid) : undefined}
              style={{ cursor: onCellClick ? 'pointer' : 'default' }}
            >
              <path d={pathD} fill={pathFill} stroke={strokeColor} strokeWidth={strokeW} />
              {cellUnits.map((u, idx) => {
                const n = cellUnits.length
                const isMulti = n > 1
                const size = isMulti ? 7 : 9
                const radius = isMulti ? HEX_SIZE * 0.32 : 0
                const angle = n === 1 ? 0 : (2 * Math.PI * idx) / n - Math.PI / 2
                const ux = x + (n === 1 ? 0 : radius * Math.cos(angle))
                const uy = y + (n === 1 ? 0 : radius * Math.sin(angle))
                const scale = isMulti ? 0.5 : 1
                return (
                  <g
                    key={u.id || u.name || idx}
                    transform={`translate(${ux}, ${uy}) scale(${scale})`}
                  >
                    <NatoUnitSymbol unit={u} size={size} x={0} y={0} />
                    <title>{u.name || u.id}</title>
                  </g>
                )
              })}
              {isScore && (
                <text x={x} y={y - HEX_SIZE - 4} textAnchor="middle" fontSize={10} fill="#e94560">
                  ★{cellData.score_value ?? ''}
                </text>
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}
