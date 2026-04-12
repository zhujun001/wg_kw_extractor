import { useState, useCallback, useEffect, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import EditorPanel from '../components/editor/EditorPanel'
import HexGridEditor from '../components/editor/HexGridEditor'
import CellEditModal from '../components/editor/CellEditModal'
import UnitEditModal from '../components/editor/UnitEditModal'
import { TERRAIN_DEFAULT_HEIGHT, TERRAIN_DEFAULT_LOGISTICS, calcTransportationLevel } from '../components/editor/editorConstants'
import { createUnitFromTemplate, DEFAULT_UNIT_TEMPLATES } from '../components/editor/UnitTemplates'
import { TERRAIN_COLORS, TERRAIN_NAMES } from '../constants/terrain'
import { getHexNeighborIds } from '../utils/hex'
import { saveBattlefield } from '../api'
import './MapEditor.css'

function createEmptyCell(terrain, fortress, logistics, transport) {
  const t = terrain || 'plain'
  return {
    height: TERRAIN_DEFAULT_HEIGHT[t] ?? 0,
    terrain: t,
    fortress_level: fortress ?? 0,
    logistics_level: logistics ?? (TERRAIN_DEFAULT_LOGISTICS[t] ?? 0.5),
    transportation_level: transport ?? calcTransportationLevel(t, null),
    transportation: null,
    score_point: false,
    score_value: 0,
    description: '',
    units: [],
  }
}

export default function MapEditor() {
  const navigate = useNavigate()
  const location = useLocation()
  const [width, setWidth] = useState(10)
  const [height, setHeight] = useState(10)
  const [grid, setGrid] = useState([])
  const [gameStart, setGameStart] = useState({ day: 1, hour: 8 })
  const [turnTime, setTurnTime] = useState({ value: 30, unit: 'minute' })
  const [totalTurns, setTotalTurns] = useState(20)
  const [attackerWinThreshold, setAttackerWinThreshold] = useState(100)
  const [defaultWeather, setDefaultWeather] = useState('clear')
  const [defaultWindLevel, setDefaultWindLevel] = useState(0)
  const [turnWeather, setTurnWeather] = useState([])
  const [defaultTerrain, setDefaultTerrain] = useState('plain')
  const [defaultFortress, setDefaultFortress] = useState(0)
  const [defaultLogistics, setDefaultLogistics] = useState(0.45)
  const [defaultTransport, setDefaultTransport] = useState(0.5)
  const [cellModalOpen, setCellModalOpen] = useState(false)
  const [editingCellId, setEditingCellId] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [panelWidth, setPanelWidth] = useState(260)
  const [resizing, setResizing] = useState(false)
  const [resizeStartX, setResizeStartX] = useState(0)
  const [resizeStartW, setResizeStartW] = useState(260)
  const [editMode, setEditMode] = useState(null)
  const [currentTerrain, setCurrentTerrain] = useState('plain')
  const [currentUnitTemplateIndex, setCurrentUnitTemplateIndex] = useState(0)
  const [customUnitTemplate, setCustomUnitTemplate] = useState(null)
  const [unitTemplateModalOpen, setUnitTemplateModalOpen] = useState(false)
  const [fillSourceCellId, setFillSourceCellId] = useState(null)
  const [cellClipboard, setCellClipboard] = useState(null)
  const [copyPending, setCopyPending] = useState(false)
  const [pasteMode, setPasteMode] = useState(false)

  const handleResizeStart = (e) => {
    e.preventDefault()
    setResizing(true)
    setResizeStartX(e.clientX)
    setResizeStartW(panelWidth)
  }

  useEffect(() => {
    if (!resizing) return
    const onMove = (e) => {
      const delta = e.clientX - resizeStartX
      setPanelWidth(Math.max(180, Math.min(480, resizeStartW + delta)))
    }
    const onUp = () => setResizing(false)
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
    return () => {
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }
  }, [resizing, resizeStartX, resizeStartW])

  const generateGrid = useCallback(() => {
    const w = Math.max(1, width)
    const h = Math.max(1, height)
    setWidth(w)
    setHeight(h)
    const newGrid = []
    for (let row = 0; row < h; row++) {
      newGrid[row] = []
      for (let col = 0; col < w; col++) {
        newGrid[row][col] = createEmptyCell(defaultTerrain, defaultFortress, defaultLogistics, defaultTransport)
      }
    }
    setGrid(newGrid)
    const def = { weather: defaultWeather, wind_level: defaultWindLevel }
    setTurnWeather(Array(totalTurns).fill(null).map(() => ({ ...def })))
  }, [width, height, defaultTerrain, defaultFortress, defaultLogistics, defaultTransport, defaultWeather, defaultWindLevel, totalTurns])

  const handleCellClick = (cid) => {
    const [row, col] = cid.split(',').map(Number)
    const cellData = grid[row]?.[col]
    if (!cellData) return

    if (copyPending) {
      setCellClipboard(JSON.parse(JSON.stringify(cellData)))
      setCopyPending(false)
      return
    }
    if (pasteMode && cellClipboard) {
      handleCellPaste(cid)
      return
    }
    if (editMode == null) {
      setEditingCellId(cid)
      setCellModalOpen(true)
    } else if (editMode === 'terrain') {
      handleCellPaintTerrain(cid)
    } else if (editMode === 'unit') {
      handleCellStampUnit(cid)
    } else if (editMode === 'fill') {
      setFillSourceCellId(cid)
    }
  }

  const handleCellPaintTerrain = (cid) => {
    const [row, col] = cid.split(',').map(Number)
    const cell = grid[row]?.[col]
    if (!cell) return
    const terrain = currentTerrain || 'plain'
    const updated = {
      ...cell,
      terrain,
      height: TERRAIN_DEFAULT_HEIGHT[terrain] ?? 0,
      logistics_level: TERRAIN_DEFAULT_LOGISTICS[terrain] ?? 0.5,
      transportation_level: calcTransportationLevel(terrain, cell.transportation),
    }
    if (terrain !== 'river' && cell.transportation === 'bridge') {
      updated.transportation = null
    }
    setGrid((g) => {
      const next = g.map((r) => [...r])
      next[row] = next[row] ? [...next[row]] : []
      next[row][col] = updated
      return next
    })
  }

  const handleCellStampUnit = (cid) => {
    if (currentUnitTemplateIndex === -1 && !customUnitTemplate) {
      setUnitTemplateModalOpen(true)
      return
    }
    const template = currentUnitTemplateIndex === -1 && customUnitTemplate
      ? customUnitTemplate
      : (DEFAULT_UNIT_TEMPLATES[currentUnitTemplateIndex] || DEFAULT_UNIT_TEMPLATES[0])
    const unit = createUnitFromTemplate(template)
    const [row, col] = cid.split(',').map(Number)
    const cell = grid[row]?.[col]
    if (!cell) return
    const updated = {
      ...cell,
      units: [...(cell.units || []), unit],
    }
    setGrid((g) => {
      const next = g.map((r) => [...r])
      next[row] = next[row] ? [...next[row]] : []
      next[row][col] = updated
      return next
    })
  }

  const handleCustomTemplateSave = (template) => {
    setCustomUnitTemplate(template)
    setCurrentUnitTemplateIndex(-1)
    setUnitTemplateModalOpen(false)
  }

  const getConnectedSameTerrain = useCallback((sourceCid) => {
    const [row, col] = sourceCid.split(',').map(Number)
    const cell = grid[row]?.[col]
    if (!cell) return []
    const srcTerrain = cell.terrain || 'plain'
    const visited = new Set()
    const result = []
    const queue = [sourceCid]
    visited.add(sourceCid)
    const h = grid.length
    const w = grid[0]?.length || 0
    while (queue.length) {
      const cid = queue.shift()
      result.push(cid)
      const [r, c] = cid.split(',').map(Number)
      for (const nid of getHexNeighborIds(r, c)) {
        if (visited.has(nid)) continue
        const [nr, nc] = nid.split(',').map(Number)
        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue
        const ncell = grid[nr]?.[nc]
        if (!ncell || (ncell.terrain || 'plain') !== srcTerrain) continue
        visited.add(nid)
        queue.push(nid)
      }
    }
    return result
  }, [grid])

  const handleFill = useCallback(() => {
    if (!fillSourceCellId) return
    const ids = getConnectedSameTerrain(fillSourceCellId)
    const terrain = currentTerrain || 'plain'
    setGrid((g) => {
      const next = g.map((r) => [...r])
      for (const cid of ids) {
        const [row, col] = cid.split(',').map(Number)
        const cell = g[row]?.[col]
        if (!cell) continue
        next[row] = next[row] ? [...next[row]] : []
        next[row][col] = {
          ...cell,
          terrain,
          height: TERRAIN_DEFAULT_HEIGHT[terrain] ?? 0,
          logistics_level: TERRAIN_DEFAULT_LOGISTICS[terrain] ?? 0.5,
          transportation_level: calcTransportationLevel(terrain, cell.transportation),
        }
        if (terrain !== 'river' && cell.transportation === 'bridge') {
          next[row][col].transportation = null
        }
      }
      return next
    })
    setFillSourceCellId(null)
  }, [fillSourceCellId, currentTerrain, getConnectedSameTerrain])

  const handleCellPaste = (cid) => {
    if (!cellClipboard) return
    const [row, col] = cid.split(',').map(Number)
    const pasted = JSON.parse(JSON.stringify(cellClipboard))
    setGrid((g) => {
      const next = g.map((r) => [...r])
      next[row] = next[row] ? [...next[row]] : []
      next[row][col] = pasted
      return next
    })
  }

  const handleCellSave = (data) => {
    if (!editingCellId) return
    const [row, col] = editingCellId.split(',').map(Number)
    setGrid((g) => {
      const next = g.map((r) => [...r])
      next[row] = next[row] ? [...next[row]] : []
      next[row][col] = data
      return next
    })
    setCellModalOpen(false)
  }

  const buildExportData = useCallback(() => ({
    width: grid.length ? (grid[0]?.length || 0) : width,
    height: grid.length || height,
    grid_type: 'hex',
    game_start: gameStart,
    turn_time: turnTime,
    total_turns: totalTurns,
    attacker_win_score_threshold: attackerWinThreshold,
    turn_weather: turnWeather.length ? turnWeather.slice(0, totalTurns) : Array(totalTurns).fill(null).map(() => ({ weather: defaultWeather, wind_level: defaultWindLevel })),
    grid: grid.length ? grid : Array(height).fill(null).map(() => Array(width).fill(null).map(() => createEmptyCell(defaultTerrain, defaultFortress, defaultLogistics, defaultTransport))),
  }), [grid, width, height, gameStart, turnTime, totalTurns, attackerWinThreshold, turnWeather, defaultWeather, defaultWindLevel, defaultTerrain, defaultFortress, defaultLogistics, defaultTransport])

  const handleExport = () => {
    const data = buildExportData()
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'battlefield_data.json'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleImport = (data) => {
    const w = data.width ?? 10
    const h = data.height ?? 10
    const g = data.grid ?? []
    setWidth(w)
    setHeight(h)
    if (Array.isArray(g) && g.length > 0) {
      setGrid(g)
    } else {
      const def = { weather: defaultWeather, wind_level: defaultWindLevel }
      const newGrid = []
      for (let row = 0; row < h; row++) {
        newGrid[row] = []
        for (let col = 0; col < w; col++) {
          newGrid[row][col] = createEmptyCell(defaultTerrain, defaultFortress, defaultLogistics, defaultTransport)
        }
      }
      setGrid(newGrid)
    }
    if (data.game_start) setGameStart(data.game_start)
    if (data.turn_time) setTurnTime(data.turn_time)
    if (data.total_turns != null) setTotalTurns(data.total_turns)
    if (data.attacker_win_score_threshold != null) setAttackerWinThreshold(data.attacker_win_score_threshold)
    if (Array.isArray(data.turn_weather) && data.turn_weather.length > 0) {
      setTurnWeather(data.turn_weather)
    } else {
      setTurnWeather(Array(data.total_turns || 20).fill(null).map(() => ({ weather: defaultWeather, wind_level: defaultWindLevel })))
    }
  }

  const handleSave = async () => {
    const battlefield = buildExportData()
    if (!battlefield.grid?.length) {
      setError('请先生成战场网格')
      return
    }
    setSaving(true)
    setError('')
    try {
      const name = window.prompt('输入战场名称', `战场 ${new Date().toLocaleDateString()}`)
      if (name === null) return
      const res = await saveBattlefield(name || '未命名战场', battlefield)
      alert(`保存成功，ID: ${res.battlefield_id}`)
      navigate('/')
    } catch (err) {
      setError(err.message || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const editingCellData = editingCellId ? (() => {
    const [row, col] = editingCellId.split(',').map(Number)
    return grid[row]?.[col]
  })() : null

  useEffect(() => {
    if (turnWeather.length === 0 && totalTurns > 0) {
      setTurnWeather(Array(totalTurns).fill(null).map(() => ({ weather: defaultWeather, wind_level: defaultWindLevel })))
    }
  }, [])

  const initialLoadedRef = useRef(false)
  useEffect(() => {
    const initial = location.state?.battlefield
    if (initial && typeof initial === 'object' && !initialLoadedRef.current) {
      initialLoadedRef.current = true
      handleImport(initial)
    }
  }, [location.state?.battlefield])

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) return
      if (e.key === 't' || e.key === 'T') {
        e.preventDefault()
        setEditMode('terrain')
      } else if (e.key === 'u' || e.key === 'U') {
        e.preventDefault()
        setEditMode('unit')
      } else if (e.key === 'e' || e.key === 'E') {
        e.preventDefault()
        setEditMode(null)
        setCopyPending(false)
        setPasteMode(false)
        setFillSourceCellId(null)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  return (
    <div className="map-editor">
      <input type="file" id="map-editor-import" accept=".json" style={{ display: 'none' }} onChange={(e) => {
        const f = e.target.files?.[0]
        if (f) {
          const r = new FileReader()
          r.onload = () => {
            try {
              handleImport(JSON.parse(r.result))
            } catch {
              alert('无效的 JSON')
            }
            e.target.value = ''
          }
          r.readAsText(f)
        }
      }} />
      <header>
        <div className="map-editor-header-title-wrap">
          <h1>战场编辑器</h1>
          <div className="map-editor-header-actions">
            <button type="button" onClick={() => document.getElementById('map-editor-import')?.click()}>导入</button>
            <button type="button" onClick={handleExport}>导出</button>
            <button type="button" onClick={handleSave} disabled={saving}>{saving ? '保存中...' : '保存'}</button>
          </div>
        </div>
        <a href="/">返回首页</a>
      </header>
      <div className="map-editor-main">
        <div className="map-editor-panel-wrap" style={{ width: panelWidth }}>
          <EditorPanel
          width={width}
          height={height}
          onWidthChange={setWidth}
          onHeightChange={setHeight}
          onGenerateGrid={generateGrid}
          gameStart={gameStart}
          onGameStartChange={setGameStart}
          turnTime={turnTime}
          onTurnTimeChange={setTurnTime}
          totalTurns={totalTurns}
          onTotalTurnsChange={(v) => {
            setTotalTurns(v)
            setTurnWeather((tw) => {
              const def = { weather: defaultWeather, wind_level: defaultWindLevel }
              const next = [...tw]
              while (next.length < v) next.push({ ...def })
              return next.slice(0, v)
            })
          }}
          attackerWinThreshold={attackerWinThreshold}
          onAttackerWinThresholdChange={setAttackerWinThreshold}
          defaultWeather={defaultWeather}
          onDefaultWeatherChange={setDefaultWeather}
          defaultWindLevel={defaultWindLevel}
          onDefaultWindLevelChange={setDefaultWindLevel}
          turnWeather={turnWeather}
          onTurnWeatherChange={setTurnWeather}
          defaultTerrain={defaultTerrain}
          onDefaultTerrainChange={setDefaultTerrain}
          defaultFortress={defaultFortress}
          onDefaultFortressChange={setDefaultFortress}
          defaultLogistics={defaultLogistics}
          onDefaultLogisticsChange={setDefaultLogistics}
          defaultTransport={defaultTransport}
          onDefaultTransportChange={setDefaultTransport}
          editMode={editMode}
          onEditModeChange={setEditMode}
          currentTerrain={currentTerrain}
          onCurrentTerrainChange={setCurrentTerrain}
          currentUnitTemplateIndex={currentUnitTemplateIndex}
          onCurrentUnitTemplateIndexChange={setCurrentUnitTemplateIndex}
          customUnitTemplate={customUnitTemplate}
          onCustomTemplateEdit={() => setUnitTemplateModalOpen(true)}
          fillSourceCellId={fillSourceCellId}
          onFill={handleFill}
          cellClipboard={cellClipboard}
          copyPending={copyPending}
          onCopyClick={() => setCopyPending(true)}
          pasteMode={pasteMode}
          onPasteClick={() => setPasteMode((p) => !p)}
        />
        </div>
        <div
          className={`map-editor-resize-handle ${resizing ? 'active' : ''}`}
          onMouseDown={handleResizeStart}
          title="拖拽调节宽度"
        />
        <div className="map-editor-grid-wrap">
          <div className="map-editor-terrain-legend">
            {Object.entries(TERRAIN_COLORS).map(([key, color]) => (
              <span key={key} className="terrain-legend-item">
                <span className="terrain-legend-color" style={{ background: color }} />
                <span className="terrain-legend-name">{TERRAIN_NAMES[key] || key}</span>
              </span>
            ))}
          </div>
          <HexGridEditor
            grid={grid}
            selectedCellId={cellModalOpen ? editingCellId : fillSourceCellId}
            onCellClick={handleCellClick}
            editMode={editMode}
            copyPending={copyPending}
            pasteMode={pasteMode}
          />
        </div>
      </div>
      {error && <p className="map-editor-error">{error}</p>}

      <CellEditModal
        open={cellModalOpen}
        cellId={editingCellId}
        cellData={editingCellData}
        onSave={handleCellSave}
        onClose={() => setCellModalOpen(false)}
      />

      <UnitEditModal
        open={unitTemplateModalOpen}
        unit={customUnitTemplate}
        onSave={handleCustomTemplateSave}
        onClose={() => setUnitTemplateModalOpen(false)}
      />
    </div>
  )
}
