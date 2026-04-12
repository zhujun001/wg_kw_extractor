import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import {
  getPhase,
  getPlayerView,
  submitOrders,
  endRound,
  runAiRed,
  runAiBlue,
  resolveRound,
} from '../api'
import HexGrid from '../components/HexGrid'
import TerrainLegend from '../components/TerrainLegend'
import UnitDetailPanel from '../components/UnitDetailPanel'
import CellDetailPanel from '../components/CellDetailPanel'
import { buildActionArrows, buildMarchRouteArrows, filterArrowsByVisibility } from '../utils/actions'
import { getAdjacentCellIds, getReachableFromCell, getScoutableCellsFallback } from '../utils/hex'
import { getStatusLabel, getTypeSortIndex, getCommandLabel, getPhaseLabel } from '../constants/status'
import { getWeatherLabel } from '../constants/weather'
import './Player.css'

const POLL_MS = 2000

/** 经验显示：数值保留2位，字符串原样 */
function formatExperience(exp) {
  if (exp == null) return '-'
  if (typeof exp === 'number') return Number(exp).toFixed(2)
  return String(exp)
}

/** 判断单位数量是否低于编制一半 */
function isNumberLow(u) {
  const num = u.number ?? 100
  const auth = u.authorized_number ?? 100
  return num < auth / 2
}

/** 判断组织度是否低于 0.5 */
function isOrgLow(u) {
  const v = u.organization_level
  return v != null && Number(v) < 0.5
}

/** 判断士气是否低于 0.5 */
function isMoraleLow(u) {
  const v = u.morale
  return v != null && Number(v) < 0.5
}
const POLL_MS_AI_VS_AI = 6000  // AI 对 AI 时延长轮询，便于观察每回合

export default function Player() {
  const { gameId } = useParams()
  const [search] = useSearchParams()
  const side = search.get('side') || 'red'

  const [view, setView] = useState(null)
  const [phaseData, setPhaseData] = useState(null)
  const [error, setError] = useState('')
  const [selectedUnit, setSelectedUnit] = useState(null)
  const [orders, setOrders] = useState([])
  const [submitting, setSubmitting] = useState(false)
  const [endingRound, setEndingRound] = useState(false)
  const [retreatMode, setRetreatMode] = useState(false)
  const [scoutMode, setScoutMode] = useState(false)
  const [marchRouteMode, setMarchRouteMode] = useState(false)
  const [marchRouteWaypoints, setMarchRouteWaypoints] = useState([])
  const [detailCell, setDetailCell] = useState(null)
  const [detailUnit, setDetailUnit] = useState(null)
  const [unitListTab, setUnitListTab] = useState('own') // 'own' | 'enemy'
  const [ownUnitStatusFilter, setOwnUnitStatusFilter] = useState('')
  const [enemyUnitStatusFilter, setEnemyUnitStatusFilter] = useState('')
  const [ownUnitNameFilter, setOwnUnitNameFilter] = useState('')
  const [enemyUnitNameFilter, setEnemyUnitNameFilter] = useState('')
  const [ownSortKey, setOwnSortKey] = useState('')
  const [ownSortOrder, setOwnSortOrder] = useState('asc')
  const [enemySortKey, setEnemySortKey] = useState('')
  const [enemySortOrder, setEnemySortOrder] = useState('asc')
  const [unitListExpanded, setUnitListExpanded] = useState(true)
  const [sidebarWidth, setSidebarWidth] = useState(280)
  const [isResizing, setIsResizing] = useState(false)
  const resizeStartRef = useRef(null)

  const phase = phaseData?.phase ?? null
  const redMode = phaseData?.red_mode ?? 'ai'
  const blueMode = phaseData?.blue_mode ?? 'ai'
  const isAiVsAi = redMode === 'ai' && blueMode === 'ai'
  const lastRoundRef = useRef(null)

  const fetchPhase = useCallback(async () => {
    if (!gameId) return null
    try {
      const res = await getPhase(gameId)
      setPhaseData(res)
      return res
    } catch (e) {
      setError(e.message)
      return null
    }
  }, [gameId])

  const fetchView = useCallback(async () => {
    if (!gameId) return
    try {
      const data = await getPlayerView(gameId, side)
      setView(data)
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }, [gameId, side])

  const runAutoPhase = useCallback(async (res) => {
    if (!res || res.phase === 'game_over') return
    // 人类参与时，end_round 会触发对方 AI 和裁判，轮询不再重复执行，避免竞态导致多回合推进
    const hasHuman = res.red_mode === 'human' || res.blue_mode === 'human'
    if (res.phase === 'awaiting_red' && res.red_mode === 'ai') {
      try {
        await runAiRed(gameId)
        await fetchPhase()
        await fetchView()
      } catch (e) {
        setError(e.message)
      }
    } else if (res.phase === 'awaiting_blue' && res.blue_mode === 'ai') {
      if (hasHuman && res.red_mode === 'human') return
      try {
        await runAiBlue(gameId)
        await fetchPhase()
        await fetchView()
      } catch (e) {
        setError(e.message)
      }
    } else if (res.phase === 'round_ready') {
      if (hasHuman) return
      try {
        await resolveRound(gameId)
        await fetchPhase()
        await fetchView()
      } catch (e) {
        setError(e.message)
      }
    }
  }, [gameId, fetchPhase, fetchView])

  useEffect(() => {
    if (!gameId) return
    let mounted = true
    const run = async () => {
      const res = await fetchPhase()
      if (!mounted) return
      await fetchView()
      await runAutoPhase(res)
    }
    run()
    const getPollMs = () => {
      const rd = phaseData?.red_mode ?? 'ai'
      const bd = phaseData?.blue_mode ?? 'ai'
      return rd === 'ai' && bd === 'ai' ? POLL_MS_AI_VS_AI : POLL_MS
    }
    const t = setInterval(async () => {
      const res = await fetchPhase()
      if (!mounted) return
      if (!res || res.phase === 'game_over') return
      await fetchView()
      await runAutoPhase(res)
    }, getPollMs())
    return () => {
      mounted = false
      clearInterval(t)
    }
  }, [gameId, phaseData?.red_mode, phaseData?.blue_mode, fetchPhase, fetchView, runAutoPhase])

  useEffect(() => {
    if (!view) return
    const cr = view.current_round ?? 0
    if (lastRoundRef.current != null && cr > lastRoundRef.current) {
      fetchPhase().then(() => fetchView())
    }
    lastRoundRef.current = cr
  }, [view?.current_round, fetchPhase, fetchView])

  const handleResizeStart = useCallback((e) => {
    e.preventDefault()
    resizeStartRef.current = { x: e.clientX, w: sidebarWidth }
    setIsResizing(true)
  }, [sidebarWidth])

  useEffect(() => {
    if (!isResizing) return
    const onMove = (e) => {
      const start = resizeStartRef.current
      if (!start) return
      const dx = e.clientX - start.x
      const newW = Math.min(600, Math.max(200, start.w - dx))
      setSidebarWidth(newW)
    }
    const onUp = () => {
      setIsResizing(false)
      resizeStartRef.current = null
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [isResizing])

  const isMyTurn = (phase === 'awaiting_red' && side === 'red') || (phase === 'awaiting_blue' && side === 'blue')
  const showEndRoundButton = isMyTurn && (side === 'red' ? redMode === 'human' : blueMode === 'human')
  const needResolve = phase === 'round_ready'

  const handleResolve = async () => {
    if (!gameId || submitting) return
    setSubmitting(true)
    try {
      await resolveRound(gameId)
      await fetchPhase()
      await fetchView()
    } catch (e) {
      setError(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  const handleEndRound = async () => {
    if (!gameId || endingRound) return
    setEndingRound(true)
    try {
      if (orders.length > 0) {
        await submitOrders(gameId, side, orders)
        setOrders([])
        setSelectedUnit(null)
        await fetchPhase()
        await fetchView()  // 指令执行后立即刷新视图，确保状态变化可见
      }
      await endRound(gameId, side)
      await fetchPhase()
      await fetchView()
    } catch (e) {
      setError(e.message)
    } finally {
      setEndingRound(false)
    }
  }

  const addOrder = (commandType, unitId, extra = {}) => {
    const order = { command_type: commandType, unit_id: unitId, ...extra }
    if (commandType === 'march' && !('waypoints' in order)) order.waypoints = []
    setOrders((prev) => {
      const filtered = prev.filter((o) => (o.unit_id || o.unitId) !== unitId)
      return [...filtered, order]
    })
  }

  const removeOrder = (index) => {
    setOrders((prev) => prev.filter((_, i) => i !== index))
  }

  const cellsForGrid = view?.cells || {}
  const foggedCellIds = useMemo(() => {
    const ids = new Set()
    if (cellsForGrid && typeof cellsForGrid === 'object') {
      for (const [cid, cell] of Object.entries(cellsForGrid)) {
        if (cell?.fogged) ids.add(cid)
      }
    }
    return ids
  }, [cellsForGrid])

  const visibleCellIds = useMemo(() => {
    const ids = new Set()
    if (cellsForGrid && typeof cellsForGrid === 'object') {
      for (const [cid, cell] of Object.entries(cellsForGrid)) {
        if (!cell?.fogged) ids.add(cid)
      }
    }
    return ids
  }, [cellsForGrid])

  if (!view) {
    return (
      <div className="player">
        <div className="player-loading">{error || '加载中...'}</div>
        <a href="/" className="back">返回首页</a>
      </div>
    )
  }

  const myUnits = view.my_units || []
  const ownUnits = view.own_units || []
  const enemyUnits = view.enemy_units || []
  const allUnits = [...ownUnits, ...enemyUnits]
  const enemyCellIds = new Set((enemyUnits || []).map((u) => u.cell_id || u.cell).filter(Boolean))
  const marchRouteClickableCells = marchRouteMode && selectedUnit
    ? (marchRouteWaypoints.length === 0
      ? (selectedUnit.reachable_cells || []).filter((cid) => !enemyCellIds.has(cid))
      : getReachableFromCell(
        marchRouteWaypoints[marchRouteWaypoints.length - 1],
        selectedUnit.type,
        cellsForGrid,
        enemyCellIds
      ))
    : []
  const adjacentForRetreat = retreatMode && selectedUnit
    ? getAdjacentCellIds(selectedUnit.cell_id || selectedUnit.cell, cellsForGrid)
    : []
  const unitsWithActions = [...myUnits, ...enemyUnits]
  const baseActionArrows = buildActionArrows(unitsWithActions)
  const orderedUnitIds = new Set((orders || []).map((o) => o.unit_id))
  const orderedUnitCells = new Set(
    (myUnits || [])
      .filter((u) => orderedUnitIds.has(u.id || u.name))
      .map((u) => u.cell_id || u.cell)
      .filter(Boolean)
  )
  const baseActionArrowsFiltered =
    orders.length > 0
      ? baseActionArrows.filter((a) => {
          if (a.type !== 'attack') return true
          if (a.party !== side) return true
          return !orderedUnitCells.has(a.from)
        })
      : baseActionArrows
  const pendingAttackArrows = (orders || [])
    .filter((o) => o.command_type === 'attack' && o.target_cell)
    .flatMap((o) => {
      const u = myUnits.find((m) => (m.id || m.name) === o.unit_id) || ownUnits.find((m) => (m.id || m.name) === o.unit_id)
      if (!u) return []
      const from = u.cell_id || u.cell
      if (!from || !o.target_cell) return []
      return [{ from, to: o.target_cell, type: 'attack', party: side }]
    })
  const marchRouteArrows = marchRouteMode && selectedUnit && marchRouteWaypoints.length > 0
    ? buildMarchRouteArrows(selectedUnit.cell_id || selectedUnit.cell, marchRouteWaypoints, side)
    : []
  const pendingMarchArrows = (orders || [])
    .filter((o) => o.command_type === 'march' && (o.waypoints?.length > 0 || o.target_cell))
    .flatMap((o) => {
      const u = myUnits.find((m) => (m.id || m.name) === o.unit_id)
      if (!u) return []
      const path = [u.cell_id || u.cell, ...(o.waypoints || []), o.target_cell].filter(Boolean)
      if (path.length < 2) return []
      return path.slice(0, -1).map((from, i) => ({ from, to: path[i + 1], type: 'march', party: side }))
    })
  const retreatPreviewArrows = retreatMode && selectedUnit
    ? (adjacentForRetreat || []).map((cid) => ({
      from: selectedUnit.cell_id || selectedUnit.cell,
      to: cid,
      type: 'retreat',
      party: side,
    }))
    : []
  const pendingRetreatArrows = (orders || [])
    .filter((o) => o.command_type === 'retreat' && o.target_cell)
    .flatMap((o) => {
      const u = myUnits.find((m) => (m.id || m.name) === o.unit_id) || ownUnits.find((m) => (m.id || m.name) === o.unit_id)
      if (!u) return []
      const from = u.cell_id || u.cell
      if (!from || !o.target_cell) return []
      return [{ from, to: o.target_cell, type: 'retreat', party: side }]
    })
  const allActionArrows = [...baseActionArrowsFiltered, ...pendingAttackArrows, ...marchRouteArrows, ...pendingMarchArrows, ...retreatPreviewArrows, ...pendingRetreatArrows]
  const actionArrows = filterArrowsByVisibility(allActionArrows, visibleCellIds)
  const ownUnitStatuses = [...new Set(ownUnits.map((u) => u.status).filter(Boolean))].sort()
  const enemyUnitStatuses = [...new Set(enemyUnits.map((u) => u.status).filter(Boolean))].sort()
  const sortUnitsByTypeAndName = (list) =>
    list.slice().sort((a, b) => {
      const typeA = getTypeSortIndex(a.type)
      const typeB = getTypeSortIndex(b.type)
      if (typeA !== typeB) return typeA - typeB
      return String(a.name || a.id || '').localeCompare(String(b.name || b.id || ''))
    })
  const getUnitSortValue = (u, key) => {
    switch (key) {
      case 'name': return String(u.name || u.id || '')
      case 'cell_id': return String(u.cell_id || u.cell || '')
      case 'status': return String(u.status || '')
      case 'number': return Number(u.number) || 0
      case 'experience': return typeof u.experience === 'number' ? u.experience : 0.5
      case 'organization_level': return Number(u.organization_level) ?? 0
      case 'morale': return Number(u.morale) ?? 0
      case 'supplies': return Number(u.supplies ?? u.supply) || 0
      default: return ''
    }
  }
  const applyUnitSort = (list, sortKey, sortOrder) => {
    if (!sortKey) return sortUnitsByTypeAndName(list)
    const dir = sortOrder === 'desc' ? -1 : 1
    return list.slice().sort((a, b) => {
      const va = getUnitSortValue(a, sortKey)
      const vb = getUnitSortValue(b, sortKey)
      const isNum = typeof va === 'number' && typeof vb === 'number'
      if (isNum) return dir * (va - vb)
      return dir * String(va).localeCompare(String(vb))
    })
  }
  const nameMatches = (u, nameFilter) =>
    !nameFilter.trim() || String(u.name || u.id || '').toLowerCase().includes(nameFilter.trim().toLowerCase())
  const filteredOwnUnits = applyUnitSort(
    (ownUnitStatusFilter ? ownUnits.filter((u) => u.status === ownUnitStatusFilter) : ownUnits).filter((u) => nameMatches(u, ownUnitNameFilter)),
    ownSortKey,
    ownSortOrder
  )
  const filteredEnemyUnits = applyUnitSort(
    (enemyUnitStatusFilter ? enemyUnits.filter((u) => u.status === enemyUnitStatusFilter) : enemyUnits).filter((u) => nameMatches(u, enemyUnitNameFilter)),
    enemySortKey,
    enemySortOrder
  )
  const scoutableCells = scoutMode && selectedUnit
    ? (selectedUnit.scoutable_cells?.length ? selectedUnit.scoutable_cells : getScoutableCellsFallback(selectedUnit, cellsForGrid))
    : []
  const detailUnitCellId = detailUnit?.cell_id || detailUnit?.cell
  const highlightCells = [
    ...(selectedUnit
      ? [
        ...(retreatMode ? adjacentForRetreat : []),
        ...(scoutMode ? scoutableCells : []),
        ...(marchRouteMode ? marchRouteClickableCells : []),
        ...(!retreatMode && !scoutMode && !marchRouteMode ? (selectedUnit.reachable_cells || []) : []),
        ...(selectedUnit.attackable_cells || []),
      ]
      : []),
    ...(detailUnitCellId ? [detailUnitCellId] : []),
  ]
  const selectedCellId = detailCell?.cell_id || (selectedUnit?.cell_id || selectedUnit?.cell)

  const victoryStatus = view?.victory_status
  const victoryLabels = {
    attacker_win: '红方（进攻方）胜利',
    defender_win: '蓝方（防御方）胜利',
  }
  const victoryText = victoryStatus && victoryStatus !== 'ongoing' ? victoryLabels[victoryStatus] : null

  return (
    <div className={`player ${isResizing ? 'resizing' : ''}`}>
      {victoryText && (
        <div className="victory-banner">
          <span className="victory-text">推演结束：{victoryText}</span>
        </div>
      )}
      <header>
        <h1>{side === 'red' ? '红方' : '蓝方'} - 兵棋推演</h1>
        <div className="status">
          回合 {(view.current_round ?? 0) + 1}/{view.max_rounds ?? '?'} | 得分 {view.attacker_score ?? 0}/{view.victory_threshold ?? 0} | 天气 {getWeatherLabel(view.weather?.weather)} | 阶段 {getPhaseLabel(phase)}
        </div>
      </header>
      <div className="player-main">
        <div className="grid-wrap">
          <TerrainLegend />
          <HexGrid
            cells={cellsForGrid}
            units={allUnits}
            scorePoints={view.score_points}
            selectedCellId={selectedCellId}
            highlightCells={highlightCells}
            foggedCellIds={foggedCellIds}
            actionArrows={actionArrows}
            myParty={side}
            onCellClick={(cid) => {
              if (selectedUnit) {
                const uid = selectedUnit.id || selectedUnit.name
                if (retreatMode && adjacentForRetreat.includes(cid)) {
                  addOrder('retreat', uid, { target_cell: cid })
                  setRetreatMode(false)
                  return
                }
                if (scoutMode && scoutableCells.includes(cid)) {
                  addOrder('scout', uid, { target_cells: [cid] })
                  setScoutMode(false)
                  return
                }
                if (marchRouteMode && marchRouteClickableCells.includes(cid)) {
                  setMarchRouteWaypoints((prev) => [...prev, cid])
                  return
                }
                if (selectedUnit.attackable_cells?.includes(cid)) {
                  addOrder('attack', uid, { target_cell: cid })
                  return
                }
                if (!retreatMode && !scoutMode && !marchRouteMode && selectedUnit.reachable_cells?.includes(cid)) {
                  addOrder('march', uid, { target_cell: cid })
                  return
                }
              }
              // 侦察/撤退/行军模式下点击非目标格时，不切换详情面板，保持指令面板可见
              if ((scoutMode || retreatMode || marchRouteMode) && selectedUnit) return
              const isSameCell = detailCell?.cell_id === cid
              setDetailCell(isSameCell ? null : (cellsForGrid[cid] || null))
              setDetailUnit(null)
              if (isSameCell || cellsForGrid[cid]) setSelectedUnit(null)
            }}
            onUnitClick={(u) => {
              const cid = u.cell_id || u.cell
              // 行军/撤退/侦察/攻击模式下，点击途径格或目标格内的己方单位符号时，视为点击该格子（添加途径点或下达指令）
              if (selectedUnit) {
                const uid = selectedUnit.id || selectedUnit.name
                if (retreatMode && adjacentForRetreat.includes(cid)) {
                  addOrder('retreat', uid, { target_cell: cid })
                  setRetreatMode(false)
                  return
                }
                if (scoutMode && scoutableCells.includes(cid)) {
                  addOrder('scout', uid, { target_cells: [cid] })
                  setScoutMode(false)
                  return
                }
                if (marchRouteMode && marchRouteClickableCells.includes(cid)) {
                  setMarchRouteWaypoints((prev) => [...prev, cid])
                  return
                }
                if (selectedUnit.attackable_cells?.includes(cid)) {
                  addOrder('attack', uid, { target_cell: cid })
                  return
                }
                if (!retreatMode && !scoutMode && !marchRouteMode && selectedUnit.reachable_cells?.includes(cid)) {
                  addOrder('march', uid, { target_cell: cid })
                  return
                }
              }
              const isSameUnit = (detailUnit?.id || detailUnit?.name) === (u.id || u.name)
              const isUnitInSelectedCell = detailCell && detailCell.cell_id === cid
              const isCurrentlySelected = (selectedUnit?.id || selectedUnit?.name) === (u.id || u.name)
              if (isUnitInSelectedCell) {
                setDetailCell(null)
                setDetailUnit(null)
              } else if (isSameUnit) {
                setDetailCell(cid ? (cellsForGrid[cid] || null) : null)
                setDetailUnit(null)
              } else {
                setDetailUnit(u)
                setDetailCell(null)
              }
              // 点击己方单位时切换选中状态（用于下达指令），优先从 myUnits 获取带 scoutable_cells 等字段的完整数据
              const fullUnit = myUnits.find((m) => (m.id || m.name) === (u.id || u.name)) || u
              setSelectedUnit(isCurrentlySelected ? null : fullUnit)
            }}
          />
        </div>
        <div className="sidebar-wrap" style={{ width: sidebarWidth }}>
          <div
            className={`sidebar-resize-handle ${isResizing ? 'resizing' : ''}`}
            onMouseDown={handleResizeStart}
            title="拖动调节宽度"
          />
          <aside>
          {detailCell ? (
            <>
              <CellDetailPanel
                cell={detailCell}
                myParty={side}
                onClose={() => { setDetailCell(null); setDetailUnit(null) }}
                onUnitClick={(u) => {
                  setDetailUnit(u)
                  if ((u.party || u.side) === side) {
                    const full = myUnits.find((m) => (m.id || m.name) === (u.id || u.name)) || u
                    setSelectedUnit(full)
                  }
                }}
                detailUnit={detailUnit}
                selectedUnit={selectedUnit}
              />
              {detailUnit && (
                <UnitDetailPanel unit={detailUnit} onClose={() => setDetailUnit(null)} />
              )}
            </>
          ) : (
            <>
              <section className={`panel unit-list-panel ${unitListExpanded ? '' : 'collapsed'}`}>
                <div className="unit-list-header">
                  <div className="unit-list-tabs">
                    <button
                      type="button"
                      className={unitListTab === 'own' ? 'active' : ''}
                      onClick={() => setUnitListTab('own')}
                    >
                      己方单位 ({ownUnits.length})
                    </button>
                    <button
                      type="button"
                      className={unitListTab === 'enemy' ? 'active' : ''}
                      onClick={() => setUnitListTab('enemy')}
                    >
                      敌方单位 ({enemyUnits.length})
                    </button>
                  </div>
                  <button
                    type="button"
                    className="unit-list-toggle"
                    onClick={() => setUnitListExpanded((v) => !v)}
                    title={unitListExpanded ? '收起' : '展开'}
                  >
                    {unitListExpanded ? '▼' : '▶'}
                  </button>
                </div>
                {unitListExpanded && unitListTab === 'own' ? (
                  <>
                    <input
                      type="text"
                      className="unit-name-filter"
                      placeholder="按部队名筛选"
                      value={ownUnitNameFilter}
                      onChange={(e) => setOwnUnitNameFilter(e.target.value)}
                    />
                    <select
                      className="unit-status-filter"
                      value={ownUnitStatusFilter}
                      onChange={(e) => setOwnUnitStatusFilter(e.target.value)}
                    >
                      <option value="">全部</option>
                      {ownUnitStatuses.map((s) => (
                        <option key={s} value={s}>{getStatusLabel(s)}</option>
                      ))}
                    </select>
                    <div className="unit-table-wrap unit-list-scroll">
                      {filteredOwnUnits.length === 0 ? (
                        <div className="unit-list-empty">暂无己方单位</div>
                      ) : (
                        <table className="unit-table">
                          <thead>
                            <tr>
                              {['name', 'cell_id', 'status', 'number', 'experience', 'organization_level', 'morale', 'supplies'].map((k) => (
                                <th
                                  key={k}
                                  className="unit-table-sortable"
                                  onClick={() => {
                                    setOwnSortKey(k)
                                    setOwnSortOrder(ownSortKey === k && ownSortOrder === 'asc' ? 'desc' : 'asc')
                                  }}
                                >
                                  {k === 'name' && '部队名称'}
                                  {k === 'cell_id' && '网格坐标'}
                                  {k === 'status' && '部队状态'}
                                  {k === 'number' && '单位数量'}
                                  {k === 'experience' && '经验'}
                                  {k === 'organization_level' && '组织度'}
                                  {k === 'morale' && '士气'}
                                  {k === 'supplies' && '补给量'}
                                  {ownSortKey === k && (ownSortOrder === 'asc' ? ' ↑' : ' ↓')}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {filteredOwnUnits.map((u) => (
                              <tr
                                key={u.id || u.name}
                                className={(selectedUnit?.id || selectedUnit?.name) === (u.id || u.name) || (detailUnit?.id || detailUnit?.name) === (u.id || u.name) ? 'selected' : ''}
                                onClick={() => {
                                  setDetailUnit(null)
                                  if (u.status === 'destroyed') {
                                    setDetailUnit(u)
                                    setSelectedUnit(null)
                                    return
                                  }
                                  setSelectedUnit((prev) => (prev && (prev.id || prev.name) === (u.id || u.name) ? null : (myUnits.find((m) => (m.id || m.name) === (u.id || u.name)) || u)))
                                }}
                              >
                                <td>{u.name || u.id}</td>
                                <td>{u.cell_id || u.cell || '-'}</td>
                                <td>{getStatusLabel(u.status)}</td>
                                <td className={isNumberLow(u) ? 'unit-table-cell-warn' : ''}>
                                  {u.authorized_number != null ? `${u.number ?? '-'}/${u.authorized_number}` : (u.number ?? '-')}
                                </td>
                                <td>{formatExperience(u.experience)}</td>
                                <td className={isOrgLow(u) ? 'unit-table-cell-warn' : ''}>
                                  {u.organization_level != null ? Number(u.organization_level).toFixed(2) : '-'}
                                </td>
                                <td className={isMoraleLow(u) ? 'unit-table-cell-warn' : ''}>
                                  {u.morale != null ? Number(u.morale).toFixed(2) : '-'}
                                </td>
                                <td>{u.supplies != null ? u.supplies : (u.supply != null ? u.supply : '-')}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </div>
                  </>
                ) : unitListExpanded ? (
                  <>
                    <input
                      type="text"
                      className="unit-name-filter"
                      placeholder="按部队名筛选"
                      value={enemyUnitNameFilter}
                      onChange={(e) => setEnemyUnitNameFilter(e.target.value)}
                    />
                    <select
                      className="unit-status-filter"
                      value={enemyUnitStatusFilter}
                      onChange={(e) => setEnemyUnitStatusFilter(e.target.value)}
                    >
                      <option value="">全部</option>
                      {enemyUnitStatuses.map((s) => (
                        <option key={s} value={s}>{getStatusLabel(s)}</option>
                      ))}
                    </select>
                    <div className="unit-table-wrap unit-list-scroll">
                      {filteredEnemyUnits.length === 0 ? (
                        <div className="unit-list-empty">暂无敌方单位</div>
                      ) : (
                        <table className="unit-table">
                          <thead>
                            <tr>
                              {['name', 'cell_id', 'status', 'number', 'experience', 'organization_level', 'morale', 'supplies'].map((k) => (
                                <th
                                  key={k}
                                  className="unit-table-sortable"
                                  onClick={() => {
                                    setEnemySortKey(k)
                                    setEnemySortOrder(enemySortKey === k && enemySortOrder === 'asc' ? 'desc' : 'asc')
                                  }}
                                >
                                  {k === 'name' && '部队名称'}
                                  {k === 'cell_id' && '网格坐标'}
                                  {k === 'status' && '部队状态'}
                                  {k === 'number' && '单位数量'}
                                  {k === 'experience' && '经验'}
                                  {k === 'organization_level' && '组织度'}
                                  {k === 'morale' && '士气'}
                                  {k === 'supplies' && '补给量'}
                                  {enemySortKey === k && (enemySortOrder === 'asc' ? ' ↑' : ' ↓')}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {filteredEnemyUnits.map((u) => (
                              <tr
                                key={u.id || u.name}
                                className={(detailUnit?.id || detailUnit?.name) === (u.id || u.name) ? 'selected' : ''}
                                onClick={() => setDetailUnit((prev) => (prev && (prev.id || prev.name) === (u.id || u.name) ? null : u))}
                              >
                                <td>{u.name || u.id}</td>
                                <td>{u.cell_id || u.cell || '-'}</td>
                                <td>{getStatusLabel(u.status)}</td>
                                <td className={isNumberLow(u) ? 'unit-table-cell-warn' : ''}>
                                  {u.authorized_number != null ? `${u.number ?? '-'}/${u.authorized_number}` : (u.number ?? '-')}
                                </td>
                                <td>{formatExperience(u.experience)}</td>
                                <td className={isOrgLow(u) ? 'unit-table-cell-warn' : ''}>
                                  {u.organization_level != null ? Number(u.organization_level).toFixed(2) : '-'}
                                </td>
                                <td className={isMoraleLow(u) ? 'unit-table-cell-warn' : ''}>
                                  {u.morale != null ? Number(u.morale).toFixed(2) : '-'}
                                </td>
                                <td>{u.supplies != null ? u.supplies : (u.supply != null ? u.supply : '-')}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </div>
                  </>
                ) : null}
              </section>
              {detailUnit && (
                <UnitDetailPanel unit={detailUnit} onClose={() => setDetailUnit(null)} />
              )}
            </>
          )}
          {isMyTurn && (!selectedUnit || selectedUnit.status === 'destroyed') && (
            <section className="panel">
              <p className="hint highlight">本回合请从上方列表或地图选择己方单位，下达指令后提交并点击「回合结束」</p>
            </section>
          )}
          {selectedUnit && selectedUnit.status !== 'destroyed' && (
            <section className="panel">
              <h3>指令 - {selectedUnit.name || selectedUnit.id}</h3>
              {!isMyTurn ? (
                <p className="hint">等待己方回合（当前阶段：{getPhaseLabel(phase)}）</p>
              ) : (
                <>
                  <div className="order-buttons">
                    <button onClick={() => addOrder('standby', selectedUnit.id || selectedUnit.name)}>待命</button>
                    <button onClick={() => addOrder('defend', selectedUnit.id || selectedUnit.name)}>防御</button>
                    <button onClick={() => addOrder('fortify', selectedUnit.id || selectedUnit.name)}>构筑工事</button>
                    <button onClick={() => addOrder('reorganize', selectedUnit.id || selectedUnit.name)}>整编</button>
                    <button onClick={() => { setRetreatMode(false); setScoutMode(false); setMarchRouteMode(!marchRouteMode); setMarchRouteWaypoints([]) }} className={marchRouteMode ? 'active' : ''}>
                      行军（设置路线）
                    </button>
                    <button onClick={() => { setScoutMode(false); setRetreatMode(!retreatMode) }} className={retreatMode ? 'active' : ''}>
                      撤退（点击相邻格）
                    </button>
                    <button onClick={() => { setRetreatMode(false); setScoutMode(!scoutMode) }} className={scoutMode ? 'active' : ''}>
                      前出侦察（点击目标格）
                    </button>
                  </div>
                  {marchRouteMode && (
                    <div className="march-route-actions">
                      {marchRouteWaypoints.length > 0 && (
                        <>
                          <p className="march-route-path">途径：{marchRouteWaypoints.join(' → ')}</p>
                          <button onClick={() => {
                            const uid = selectedUnit.id || selectedUnit.name
                            const target = marchRouteWaypoints[marchRouteWaypoints.length - 1]
                            const waypoints = marchRouteWaypoints.slice(0, -1)
                            addOrder('march', uid, { target_cell: target, waypoints })
                            setMarchRouteMode(false)
                            setMarchRouteWaypoints([])
                          }}>确认路线</button>
                        </>
                      )}
                      <button className="secondary" onClick={() => { setMarchRouteMode(false); setMarchRouteWaypoints([]) }}>取消路线</button>
                    </div>
                  )}
                  <p className="hint">行军/攻击：点击高亮格子。行军路线：先点「行军（设置路线）」再依次点击途径格。撤退：先点撤退再点相邻格。侦察：先点前出侦察再点目标格</p>
                </>
              )}
            </section>
          )}
          {orders.length > 0 && (
            <section className="panel">
              <h3>待执行指令 ({orders.length})</h3>
              <ul className="order-list">
                {orders.map((o, i) => (
                  <li key={i} className="order-item">
                    <span>
                      {getCommandLabel(o.command_type)} - {o.unit_id}
                      {o.target_cell && ` → ${o.target_cell}`}
                      {o.target_cells && o.target_cells.length > 0 && ` → ${o.target_cells.join(', ')}`}
                    </span>
                    <button type="button" className="order-remove-btn" onClick={() => removeOrder(i)} aria-label="删除">×</button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {showEndRoundButton && (
            <section className="panel">
              <button onClick={handleEndRound} disabled={endingRound}>回合结束</button>
              <p className="hint">点击后将自动提交本回合指令并结束回合，轮到对方或进入战斗结算</p>
            </section>
          )}
          {/* 玩家界面：敌方 AI 自动运行，不显示运行按钮；裁判界面可手动触发 */}
          {needResolve && (
            <section className="panel">
              <button onClick={handleResolve} disabled={submitting}>战斗结算并推进回合</button>
            </section>
          )}
          </aside>
        </div>
      </div>
      {error && <div className="error">{error}</div>}
      <a href="/" className="back">返回首页</a>
    </div>
  )
}
