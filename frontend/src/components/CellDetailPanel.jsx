import { useState, useMemo } from 'react'
import { getStatusLabel, getTypeSortIndex } from '../constants/status'

/** 经验显示：数值保留2位，字符串原样 */
function formatExperience(exp) {
  if (exp == null) return '-'
  if (typeof exp === 'number') return Number(exp).toFixed(2)
  return String(exp)
}

function isNumberLow(u) {
  const num = u.number ?? 100
  const auth = u.authorized_number ?? 100
  return num < auth / 2
}

function isOrgLow(u) {
  const v = u.organization_level
  return v != null && Number(v) < 0.5
}

function isMoraleLow(u) {
  const v = u.morale
  return v != null && Number(v) < 0.5
}

export default function CellDetailPanel({
  cell,
  myParty,
  onClose,
  onUnitClick,
  detailUnit,
  selectedUnit,
}) {
  const [unitListTab, setUnitListTab] = useState('own') // 'own' | 'enemy' 或 'red' | 'blue'

  if (!cell) return null

  const units = cell.units || []
  const cellId = cell.cell_id ?? '-'

  // 有 myParty 时：己方/敌方；无时：红方/蓝方
  const tabA = myParty ? 'own' : 'red'
  const tabB = myParty ? 'enemy' : 'blue'
  const labelA = myParty ? '己方单位' : '红方单位'
  const labelB = myParty ? '敌方单位' : '蓝方单位'

  const ownUnits = myParty
    ? units.filter((u) => u.party === myParty)
    : units.filter((u) => (u.party || u.side) === 'red')
  const enemyUnits = myParty
    ? units.filter((u) => u.party !== myParty)
    : units.filter((u) => (u.party || u.side) === 'blue')

  const sortUnitsByTypeAndName = (list) =>
    list.slice().sort((a, b) => {
      const typeA = getTypeSortIndex(a.type)
      const typeB = getTypeSortIndex(b.type)
      if (typeA !== typeB) return typeA - typeB
      return String(a.name || a.id || '').localeCompare(String(b.name || b.id || ''))
    })

  const sortedOwn = useMemo(() => sortUnitsByTypeAndName(ownUnits), [ownUnits])
  const sortedEnemy = useMemo(() => sortUnitsByTypeAndName(enemyUnits), [enemyUnits])

  const currentTab = unitListTab
  const currentUnits = currentTab === tabA ? sortedOwn : sortedEnemy
  const emptyText = currentTab === tabA
    ? (myParty ? '暂无己方单位' : '暂无红方单位')
    : (myParty ? '暂无敌方单位' : '暂无蓝方单位')

  const handleRowClick = (u) => {
    if (onUnitClick) onUnitClick(u)
  }

  const isRowSelected = (u) => {
    const uid = u.id || u.name
    if (detailUnit && (detailUnit.id || detailUnit.name) === uid) return true
    if (selectedUnit && (selectedUnit.id || selectedUnit.name) === uid) return true
    return false
  }

  const renderUnitTable = (unitList) => (
    <div className="unit-table-wrap unit-list-scroll">
      {unitList.length === 0 ? (
        <div className="unit-list-empty">{emptyText}</div>
      ) : (
        <table className="unit-table">
          <thead>
            <tr>
              <th>部队名称</th>
              <th>网格坐标</th>
              <th>部队状态</th>
              <th>单位数量</th>
              <th>经验</th>
              <th>组织度</th>
              <th>士气</th>
              <th>补给量</th>
            </tr>
          </thead>
          <tbody>
            {unitList.map((u) => (
              <tr
                key={u.id || u.name}
                className={isRowSelected(u) ? 'selected' : ''}
                onClick={() => handleRowClick(u)}
              >
                <td>{u.name || u.id || '-'}</td>
                <td>{u.cell_id || u.cell || cellId}</td>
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
  )

  return (
    <section className="detail-panel cell-detail-panel">
      <div className="detail-panel-header">
        <h3>格子详情</h3>
        {onClose && (
          <button type="button" className="detail-panel-close" onClick={onClose} aria-label="关闭">
            ×
          </button>
        )}
      </div>
      <div className="cell-detail-body">
        <div className="cell-units-section">
          <div className="unit-list-header unit-list-header-no-toggle">
            <div className="unit-list-tabs">
              <button
                type="button"
                className={currentTab === tabA ? 'active' : ''}
                onClick={() => setUnitListTab(tabA)}
              >
                {labelA} ({ownUnits.length})
              </button>
              <button
                type="button"
                className={currentTab === tabB ? 'active' : ''}
                onClick={() => setUnitListTab(tabB)}
              >
                {labelB} ({enemyUnits.length})
              </button>
            </div>
          </div>
          {renderUnitTable(currentUnits)}
        </div>
      </div>
    </section>
  )
}
