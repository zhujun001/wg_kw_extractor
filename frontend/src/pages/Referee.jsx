import { useState, useEffect, useCallback, useRef } from 'react'
import { useParams } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { getPhase, getRefereeView, runAiRed, runAiBlue, resolveRound } from '../api'
import HexGrid from '../components/HexGrid'
import TerrainLegend from '../components/TerrainLegend'
import UnitDetailPanel from '../components/UnitDetailPanel'
import CellDetailPanel from '../components/CellDetailPanel'
import { buildActionArrows } from '../utils/actions'
import { getStatusLabel, getTypeSortIndex, getPhaseLabel } from '../constants/status'
import { getWeatherLabel } from '../constants/weather'
import './Referee.css'

const POLL_MS = 2000

/** 从 RunOutput 字符串中提取 content 字段（兼容旧数据） */
function extractAgentContent(raw) {
  const s = String(raw || '')
  const m = s.match(/content='((?:[^'\\]|\\.)*)'/)
  if (m) return m[1].replace(/\\n/g, '\n').replace(/\\'/g, "'")
  return s
}

const AGENT_LABELS = { red_staff: '红方参谋', blue_staff: '蓝方参谋', referee: '战场裁判' }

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

const TERRAIN_NAMES = { plain: '平原', hill: '丘陵', mountain: '山地', highland: '高地', river: '河流', jungle: '丛林', forest: '森林' }
const UNIT_TYPE_NAMES = { infantry: '步兵', mechanized_infantry: '机械化步兵', tank: '坦克', special_forces: '特种部队', artillery: '炮兵', drone: '无人机', air_defense: '防空', electronic_warfare: '电子战' }

/** 若为战斗结算 JSON，转为可读 Markdown（兼容旧数据） */
function formatCombatResultIfJson(phase, content) {
  if (phase !== 'combat_resolution') return content
  const s = String(content || '').trim()
  if (!s.startsWith('{')) return content
  try {
    const data = JSON.parse(s)
    const roundNum = data.round ?? 0
    const total = data.total_engagements ?? 0
    const results = data.results ?? []
    const lines = [`## 第 ${roundNum + 1} 回合战斗结算`, '', `本回合共发生 **${total}** 场交战。`, '']
    if (total === 0) {
      lines.push('没有发生战斗冲突。')
      return lines.join('\n')
    }
    results.forEach((eng, i) => {
      const target = eng.target_cell || '?'
      const terrain = (TERRAIN_NAMES[eng.terrain?.terrain] || eng.terrain?.terrain) || '平原'
      lines.push(`### 交战 ${i + 1}：格子 ${target}（${terrain}）`, '')
      lines.push(`- **攻击方**：${(eng.attackers || []).join(', ')}`)
      lines.push(`- **防御方**：${(eng.defenders || []).join(', ')}`)
      if (eng.message) lines.push(`- **说明**：${eng.message}`)
      lines.push('')
        ; (eng.damage_results || []).forEach((dr) => {
          const u = dr.unit || {}
          const name = u.name || u._uid || '?'
          const side = u.party === 'red' ? '红方' : '蓝方'
          const typeCn = UNIT_TYPE_NAMES[u.type] || u.type || '-'
          const casualty = dr.casualty ?? 0
          const orgDmg = (dr.organization_damage ?? 0) * 100
          const moraleDmg = (dr.morale_damage ?? 0) * 100
          const newOrg = ((dr.new_organization ?? 0) * 100).toFixed(1)
          const newMorale = ((dr.new_morale ?? 0) * 100).toFixed(1)
          const newNum = dr.new_number ?? '-'
          const auth = u.authorized_number ?? '-'
          const status = getStatusLabel(dr.new_status)
          lines.push(`**${side} ${name}**（${typeCn}）`)
          lines.push(`- 人员损失：${casualty} 人（当前 ${newNum}/${auth}）`)
          lines.push(`- 组织度损伤：${orgDmg.toFixed(1)}%（当前 ${newOrg}%）`)
          lines.push(`- 士气损伤：${moraleDmg.toFixed(1)}%（当前 ${newMorale}%）`)
          lines.push(`- 状态：${status}`, '')
        })
    })
    return lines.join('\n')
  } catch {
    return content
  }
}

export default function Referee() {
  const { gameId } = useParams()
  const [view, setView] = useState(null)
  const [phase, setPhase] = useState(null)
  const [error, setError] = useState('')
  const [resolving, setResolving] = useState(false)
  const [detailUnit, setDetailUnit] = useState(null)
  const [detailCell, setDetailCell] = useState(null)
  const [unitListTab, setUnitListTab] = useState('red') // 'red' | 'blue'
  const [redUnitStatusFilter, setRedUnitStatusFilter] = useState('')
  const [blueUnitStatusFilter, setBlueUnitStatusFilter] = useState('')
  const [redUnitNameFilter, setRedUnitNameFilter] = useState('')
  const [blueUnitNameFilter, setBlueUnitNameFilter] = useState('')
  const [redSortKey, setRedSortKey] = useState('')
  const [redSortOrder, setRedSortOrder] = useState('asc')
  const [blueSortKey, setBlueSortKey] = useState('')
  const [blueSortOrder, setBlueSortOrder] = useState('asc')
  const [unitListExpanded, setUnitListExpanded] = useState(true)
  const [selectedRound, setSelectedRound] = useState(null)
  const [agentOutputTab, setAgentOutputTab] = useState('red_staff') // 'red_staff' | 'blue_staff' | 'referee'
  const [sidebarWidth, setSidebarWidth] = useState(280)
  const [isResizing, setIsResizing] = useState(false)
  const resizeStartRef = useRef(null)
  const lastRoundRef = useRef(null)

  const fetchData = useCallback(async () => {
    if (!gameId) return null
    try {
      const [phaseRes, viewRes] = await Promise.all([
        getPhase(gameId),
        getRefereeView(gameId),
      ])
      setPhase(phaseRes.phase)
      setView(viewRes)
      setError('')
      return phaseRes
    } catch (e) {
      setError(e.message)
      return null
    }
  }, [gameId])

  useEffect(() => {
    if (!view) return
    const rounds = [...new Set((view.agent_output || []).map((h) => h.round).filter((r) => r != null))].sort((a, b) => b - a)
    const sessionRound = view.current_round ?? (view.summary || {}).current_round ?? 0
    const historyRound = sessionRound + 1
    setSelectedRound((prev) => {
      if (prev == null) return rounds.includes(historyRound) ? historyRound : (rounds[0] ?? historyRound)
      if (rounds.length > 0 && !rounds.includes(prev)) return rounds[0]
      return prev
    })
  }, [view])

  useEffect(() => {
    if (!gameId) return
    fetchData()
    const t = setInterval(async () => {
      const phaseRes = await fetchData()
      if (!phaseRes || phaseRes.phase === 'game_over') return
      if (resolving) return
      const isAiVsAi = phaseRes.red_mode === 'ai' && phaseRes.blue_mode === 'ai'
      if (!isAiVsAi) return
      if (phaseRes.phase === 'awaiting_red' && phaseRes.red_mode === 'ai') {
        try {
          await runAiRed(gameId)
          await fetchData()
        } catch (e) {
          setError(e.message)
        }
      } else if (phaseRes.phase === 'awaiting_blue' && phaseRes.blue_mode === 'ai') {
        try {
          await runAiBlue(gameId)
          await fetchData()
        } catch (e) {
          setError(e.message)
        }
      } else if (phaseRes.phase === 'round_ready') {
        try {
          await resolveRound(gameId)
          await fetchData()
        } catch (e) {
          setError(e.message)
        }
      }
    }, POLL_MS)
    return () => clearInterval(t)
  }, [gameId, fetchData])

  useEffect(() => {
    if (!view) return
    const cr = view.current_round ?? (view.summary || {}).current_round ?? 0
    if (lastRoundRef.current != null && cr > lastRoundRef.current) {
      fetchData()
    }
    lastRoundRef.current = cr
  }, [view?.current_round, view?.summary?.current_round, fetchData])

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

  const handleResolve = async () => {
    if (!gameId || resolving) return
    setResolving(true)
    try {
      await resolveRound(gameId)
      await fetchData()
    } catch (e) {
      setError(e.message)
    } finally {
      setResolving(false)
    }
  }

  if (!view) {
    return <div className="referee-loading">加载中...</div>
  }

  const state = view.state || {}
  const grid = state.grid || []
  const allUnits = view.all_units || []
  const cellsForGrid = Object.fromEntries(
    grid.flatMap((row, ri) =>
      row.map((cell, ci) => {
        const cid = `${ri},${ci}`
        const cellUnits = allUnits.filter((u) => (u.cell_id || u.cell) === cid)
        return [cid, { ...cell, row: ri, col: ci, cell_id: cid, units: cell.units ?? cellUnits }]
      })
    )
  )
  const summary = view.summary || {}
  const currentRound = summary.current_round ?? 0
  const maxRounds = summary.max_rounds ?? 48
  const attackerScore = summary.attacker_score ?? 0
  const victoryThreshold = summary.victory_threshold ?? 100
  const agentOutput = view.agent_output || []
  const actionArrows = buildActionArrows(allUnits)
  const redUnits = allUnits.filter((u) => (u.party || u.side) === 'red')
  const blueUnits = allUnits.filter((u) => (u.party || u.side) === 'blue')
  const redUnitStatuses = [...new Set(redUnits.map((u) => u.status).filter(Boolean))].sort()
  const blueUnitStatuses = [...new Set(blueUnits.map((u) => u.status).filter(Boolean))].sort()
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
  const filteredRedUnits = applyUnitSort(
    (redUnitStatusFilter ? redUnits.filter((u) => u.status === redUnitStatusFilter) : redUnits).filter((u) => nameMatches(u, redUnitNameFilter)),
    redSortKey,
    redSortOrder
  )
  const filteredBlueUnits = applyUnitSort(
    (blueUnitStatusFilter ? blueUnits.filter((u) => u.status === blueUnitStatusFilter) : blueUnits).filter((u) => nameMatches(u, blueUnitNameFilter)),
    blueSortKey,
    blueSortOrder
  )
  const scorePoints = (summary.score_points?.config && Object.entries(summary.score_points.config).map(([cid, pts]) => ({
    cell_id: cid,
    value: pts,
    captured: (summary.score_points?.captured_ids || []).includes(cid),
  }))) || []

  const victoryStatus = summary?.victory_status
  const victoryLabels = {
    attacker_win: '红方（进攻方）胜利',
    defender_win: '蓝方（防御方）胜利',
  }
  const victoryText = victoryStatus && victoryStatus !== 'ongoing' ? victoryLabels[victoryStatus] : null

  return (
    <div className={`referee ${isResizing ? 'resizing' : ''}`}>
      {victoryText && (
        <div className="victory-banner">
          <span className="victory-text">推演结束：{victoryText}</span>
        </div>
      )}
      <header>
        <h1>裁判视角 - 兵棋推演</h1>
        <div className="status">
          回合 {currentRound + 1}/{maxRounds} | 得分 {attackerScore}/{victoryThreshold} | 天气 {getWeatherLabel(view.weather?.weather)} | 阶段 {getPhaseLabel(phase)}
        </div>
      </header>
      <div className="referee-main">
        <div className="grid-wrap">
          <TerrainLegend />
          <HexGrid
            cells={cellsForGrid}
            units={allUnits}
            scorePoints={scorePoints}
            selectedCellId={detailCell?.cell_id || (detailUnit && (detailUnit.cell_id || detailUnit.cell))}
            highlightCells={[]}
            actionArrows={actionArrows}
            onCellClick={(cid) => {
              const isSameCell = detailCell?.cell_id === cid
              setDetailCell(isSameCell ? null : (cellsForGrid[cid] || null))
              setDetailUnit(null)
            }}
            onUnitClick={(u) => {
              const isSameUnit = (detailUnit?.id || detailUnit?.name) === (u.id || u.name)
              const cid = u.cell_id || u.cell
              const isUnitInSelectedCell = detailCell && detailCell.cell_id === cid
              if (isUnitInSelectedCell) {
                // 在已选中的格子中点击部队符号 -> 撤销选中
                setDetailCell(null)
                setDetailUnit(null)
              } else if (isSameUnit) {
                // 在单位列表中选中单位后，点击地图上的该单位 -> 切换为格子详情
                setDetailCell(cid ? (cellsForGrid[cid] || null) : null)
                setDetailUnit(null)
              } else {
                setDetailUnit(u)
                setDetailCell(null)
              }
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
                onClose={() => { setDetailCell(null); setDetailUnit(null) }}
                onUnitClick={(u) => setDetailUnit(u)}
                detailUnit={detailUnit}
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
                      className={unitListTab === 'red' ? 'active' : ''}
                      onClick={() => setUnitListTab('red')}
                    >
                      红方单位 ({redUnits.length})
                    </button>
                    <button
                      type="button"
                      className={unitListTab === 'blue' ? 'active' : ''}
                      onClick={() => setUnitListTab('blue')}
                    >
                      蓝方单位 ({blueUnits.length})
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
                {unitListExpanded && unitListTab === 'red' ? (
                  <>
                    <input
                      type="text"
                      className="unit-name-filter"
                      placeholder="按部队名筛选"
                      value={redUnitNameFilter}
                      onChange={(e) => setRedUnitNameFilter(e.target.value)}
                    />
                    <select
                      className="unit-status-filter"
                      value={redUnitStatusFilter}
                      onChange={(e) => setRedUnitStatusFilter(e.target.value)}
                    >
                      <option value="">全部</option>
                      {redUnitStatuses.map((s) => (
                        <option key={s} value={s}>{getStatusLabel(s)}</option>
                      ))}
                    </select>
                    <div className="unit-table-wrap unit-list-scroll">
                      {filteredRedUnits.length === 0 ? (
                        <div className="unit-list-empty">暂无红方单位</div>
                      ) : (
                        <table className="unit-table">
                          <thead>
                            <tr>
                              {['name', 'cell_id', 'status', 'number', 'experience', 'organization_level', 'morale', 'supplies'].map((k) => (
                                <th
                                  key={k}
                                  className="unit-table-sortable"
                                  onClick={() => {
                                    setRedSortKey(k)
                                    setRedSortOrder(redSortKey === k && redSortOrder === 'asc' ? 'desc' : 'asc')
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
                                  {redSortKey === k && (redSortOrder === 'asc' ? ' ↑' : ' ↓')}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {filteredRedUnits.map((u) => (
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
                ) : unitListExpanded ? (
                  <>
                    <input
                      type="text"
                      className="unit-name-filter"
                      placeholder="按部队名筛选"
                      value={blueUnitNameFilter}
                      onChange={(e) => setBlueUnitNameFilter(e.target.value)}
                    />
                    <select
                      className="unit-status-filter"
                      value={blueUnitStatusFilter}
                      onChange={(e) => setBlueUnitStatusFilter(e.target.value)}
                    >
                      <option value="">全部</option>
                      {blueUnitStatuses.map((s) => (
                        <option key={s} value={s}>{getStatusLabel(s)}</option>
                      ))}
                    </select>
                    <div className="unit-table-wrap unit-list-scroll">
                      {filteredBlueUnits.length === 0 ? (
                        <div className="unit-list-empty">暂无蓝方单位</div>
                      ) : (
                        <table className="unit-table">
                          <thead>
                            <tr>
                              {['name', 'cell_id', 'status', 'number', 'experience', 'organization_level', 'morale', 'supplies'].map((k) => (
                                <th
                                  key={k}
                                  className="unit-table-sortable"
                                  onClick={() => {
                                    setBlueSortKey(k)
                                    setBlueSortOrder(blueSortKey === k && blueSortOrder === 'asc' ? 'desc' : 'asc')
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
                                  {blueSortKey === k && (blueSortOrder === 'asc' ? ' ↑' : ' ↓')}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {filteredBlueUnits.map((u) => (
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
          {phase === 'round_ready' && (
            <section className="panel resolve-panel">
              <button onClick={handleResolve} disabled={resolving}>战斗结算并推进回合</button>
            </section>
          )}
          <section className="agent-output">
            <h3>智能体输出</h3>
            {(() => {
              const rounds = [...new Set(agentOutput.map((h) => h.round).filter((r) => r != null))].sort((a, b) => b - a)
              const sessionRound = view.current_round ?? currentRound ?? 0
              const effectiveRound = selectedRound ?? (rounds.includes(sessionRound + 1) ? sessionRound + 1 : (rounds[0] ?? 1))
              const filteredByRound = agentOutput.filter((h) => h.round === effectiveRound)
              const redItems = filteredByRound.filter((h) => h.agent === 'red_staff')
              const blueItems = filteredByRound.filter((h) => h.agent === 'blue_staff')
              const refereeItems = filteredByRound.filter((h) => h.agent === 'referee')
              const currentTabItems = agentOutputTab === 'red_staff' ? redItems : agentOutputTab === 'blue_staff' ? blueItems : refereeItems
              const PHASE_LABELS = {
                referee_summary: '战场态势',
                combat_resolution: '战斗结算',
                score_update: '得分更新',
                victory_check: '胜负判定',
                advance_round: '回合推进',
                red_orders: '红方指令',
                blue_orders: '蓝方指令',
              }
              return (
                <>
                  <div className="agent-output-controls">
                    <select
                      className="round-select"
                      value={effectiveRound}
                      onChange={(e) => setSelectedRound(Number(e.target.value))}
                    >
                      {(rounds.length === 0 ? [effectiveRound] : rounds).map((r) => (
                        <option key={r} value={r}>第 {r} 回合</option>
                      ))}
                    </select>
                    <div className="agent-output-tabs">
                      <button
                        type="button"
                        className={agentOutputTab === 'red_staff' ? 'active' : ''}
                        onClick={() => setAgentOutputTab('red_staff')}
                      >
                        红方参谋
                      </button>
                      <button
                        type="button"
                        className={agentOutputTab === 'blue_staff' ? 'active' : ''}
                        onClick={() => setAgentOutputTab('blue_staff')}
                      >
                        蓝方参谋
                      </button>
                      <button
                        type="button"
                        className={agentOutputTab === 'referee' ? 'active' : ''}
                        onClick={() => setAgentOutputTab('referee')}
                      >
                        裁判
                      </button>
                    </div>
                  </div>
                  <div className="output-list">
                    {currentTabItems.length === 0 ? (
                      (agentOutputTab === 'red_staff' && view.red_mode === 'human') ||
                        (agentOutputTab === 'blue_staff' && view.blue_mode === 'human') ? (
                        <p className="muted">人类玩家操作（本回合暂无记录）</p>
                      ) : (
                        <p className="muted">该回合暂无输出</p>
                      )
                    ) : agentOutputTab === 'referee' && refereeItems.length > 1 ? (
                      refereeItems.map((item, i) => {
                        let content = extractAgentContent(item.content)
                        content = formatCombatResultIfJson(item.phase, content)
                        const phaseLabel = PHASE_LABELS[item.phase] || item.phase
                        return (
                          <div key={i} className="output-item">
                            <div className="output-meta">{phaseLabel}</div>
                            <div className="output-content markdown-body">
                              <ReactMarkdown>{content}</ReactMarkdown>
                            </div>
                          </div>
                        )
                      })
                    ) : (
                      currentTabItems.map((item, i) => {
                        let content = extractAgentContent(item.content)
                        content = formatCombatResultIfJson(item.phase, content)
                        const agentLabel = AGENT_LABELS[item.agent] || item.agent
                        return (
                          <div key={i} className="output-item">
                            <div className="output-meta">
                              [{item.phase}] {agentLabel}
                            </div>
                            <div className="output-content markdown-body">
                              <ReactMarkdown>{content}</ReactMarkdown>
                            </div>
                          </div>
                        )
                      })
                    )}
                  </div>
                </>
              )
            })()}
          </section>
          </aside>
        </div>
      </div>
      {error && <div className="error">{error}</div>}
      <a href="/" className="back">返回首页</a>
    </div>
  )
}
