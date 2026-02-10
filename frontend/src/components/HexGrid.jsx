import { useState, useMemo } from 'react'
import { hexToPixel, getHexPoints, parseCellId } from '../utils/hex'
import { TERRAIN_COLORS, TERRAIN_NAMES, TRANSPORT_NAMES } from '../constants/terrain'
import ActionArrows from './ActionArrows'
import NatoUnitSymbol from './NatoUnitSymbol'

const HEX_SIZE = 28;

export default function HexGrid({ cells, units, scorePoints, onCellClick, onUnitClick, myParty, selectedCellId, highlightCells = [], foggedCellIds, actionArrows = [] }) {
  const [hoveredCell, setHoveredCell] = useState(null) // { cid, x, y }
  const cellEntries = useMemo(() => {
    if (!cells || typeof cells !== 'object') return [];
    return Object.entries(cells);
  }, [cells]);

  const unitsByCell = useMemo(() => {
    const map = {};
    (units || []).forEach((u) => {
      const cid = u.cell_id || u.cell;
      if (cid) {
        if (!map[cid]) map[cid] = [];
        map[cid].push(u);
      }
    });
    return map;
  }, [units]);

  const scorePointSet = useMemo(() => {
    const set = new Set();
    (scorePoints || []).forEach((sp) => {
      if (sp.cell_id) set.add(sp.cell_id);
    });
    return set;
  }, [scorePoints]);

  const highlightSet = useMemo(() => new Set(highlightCells || []), [highlightCells]);
  const foggedSet = useMemo(() => {
    if (!foggedCellIds) return new Set();
    return foggedCellIds instanceof Set ? foggedCellIds : new Set(foggedCellIds || []);
  }, [foggedCellIds]);

  if (cellEntries.length === 0) {
    return <div className="hex-grid-empty">暂无网格数据</div>
  }

  const allPoints = cellEntries.map(([cid]) => {
    const p = parseCellId(cid);
    return p ? { ...hexToPixel(p.row, p.col, HEX_SIZE), cid, row: p.row, col: p.col } : null;
  }).filter(Boolean);

  const minX = Math.min(...allPoints.map((p) => p.x - HEX_SIZE));
  const maxX = Math.max(...allPoints.map((p) => p.x + HEX_SIZE));
  const minY = Math.min(...allPoints.map((p) => p.y - HEX_SIZE));
  const maxY = Math.max(...allPoints.map((p) => p.y + HEX_SIZE));
  const width = maxX - minX + 40;
  const height = maxY - minY + 40;

  const hoveredCellData = hoveredCell && cells[hoveredCell.cid] ? cells[hoveredCell.cid] : null
  const terrainName = hoveredCellData ? (TERRAIN_NAMES[hoveredCellData.terrain] || hoveredCellData.terrain || '-') : null
  const transportName = hoveredCellData?.transportation ? (TRANSPORT_NAMES[hoveredCellData.transportation] || hoveredCellData.transportation) : null

  return (
    <div className="hex-grid-wrap">
    <svg
      width={Math.min(width, 1200)}
      height={Math.min(height, 900)}
      viewBox={`${minX - 20} ${minY - 20} ${width} ${height}`}
      style={{ maxWidth: '100%', display: 'block' }}
    >
      {allPoints.map(({ x, y, cid, row, col }) => {
        const pts = getHexPoints(x, y, HEX_SIZE);
        const pathD = pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ') + ' Z';
        const isScore = scorePointSet.has(cid);
        const isSelected = selectedCellId === cid;
        const isHighlight = highlightSet.has(cid);
        const cellUnits = unitsByCell[cid] || [];
        const cellData = cells[cid] || {};
        const terrain = cellData.terrain || 'plain';
        const baseFill = TERRAIN_COLORS[terrain] || '#0f3460';
        const pathFill = isSelected ? '#4a6fa5' : isHighlight ? '#2d4a6f' : baseFill;
        const strokeColor = isSelected ? '#4ecdc4' : isScore ? '#e94560' : '#16213e';
        const strokeW = isSelected ? 3 : isScore ? 2 : 1;
        const isFogged = foggedSet.has(cid);

        return (
          <g
            key={cid}
            onClick={() => onCellClick && onCellClick(cid)}
            onMouseEnter={(e) => setHoveredCell({ cid, x: e.clientX, y: e.clientY })}
            onMouseLeave={() => setHoveredCell(null)}
            style={{ cursor: onCellClick ? 'pointer' : 'default' }}
          >
            <path
              d={pathD}
              fill={pathFill}
              stroke={strokeColor}
              strokeWidth={strokeW}
            />
            {isFogged && (
              <path d={pathD} fill="rgba(0,0,0,0.55)" stroke="none" />
            )}
            {cellUnits.map((u, idx) => {
              const isOwn = !myParty || u.party === myParty;
              const handleUnitClick = (e) => {
                e.stopPropagation();
                if (isOwn && onUnitClick) onUnitClick(u);
              };
              const n = cellUnits.length;
              const isMulti = n > 1;
              const size = isMulti ? 7 : 9;
              const radius = isMulti ? HEX_SIZE * 0.32 : 0;
              const angle = n === 1 ? 0 : (2 * Math.PI * idx) / n - Math.PI / 2;
              const ux = x + (n === 1 ? 0 : radius * Math.cos(angle));
              const uy = y + (n === 1 ? 0 : radius * Math.sin(angle));
              const scale = isMulti ? 0.5 : 1;
              return (
                <g
                  key={u.id || u.name}
                  onClick={handleUnitClick}
                  style={{ cursor: isOwn && onUnitClick ? 'pointer' : 'default' }}
                  pointerEvents={isOwn && onUnitClick ? 'auto' : 'none'}
                  transform={`translate(${ux}, ${uy}) scale(${scale})`}
                >
                  <NatoUnitSymbol unit={u} size={size} x={0} y={0} />
                  <title>{u.name || u.id}</title>
                </g>
              );
            })}
            {isScore && (
              <text x={x} y={y - HEX_SIZE - 4} textAnchor="middle" fontSize={10} fill="#e94560">
                ★
              </text>
            )}
          </g>
        );
      })}
      <ActionArrows arrows={actionArrows} cells={cells} hexSize={HEX_SIZE} />
    </svg>
    {hoveredCell && hoveredCellData && (
      <div
        className="hex-cell-tooltip"
        style={{ left: hoveredCell.x + 12, top: hoveredCell.y + 12 }}
      >
        <div className="hex-cell-tooltip-title">网格属性</div>
        <dl>
          <div><dt>坐标</dt><dd>{hoveredCell.cid}</dd></div>
          <div><dt>地形</dt><dd>{terrainName}</dd></div>
          <div><dt>堡垒等级</dt><dd>{hoveredCellData.fortress_level != null ? Number(hoveredCellData.fortress_level).toFixed(2) : '-'}</dd></div>
          <div><dt>交通等级</dt><dd>{hoveredCellData.transportation_level != null ? Number(hoveredCellData.transportation_level).toFixed(2) : '-'}</dd></div>
          <div><dt>后勤等级</dt><dd>{hoveredCellData.logistics_level != null ? Number(hoveredCellData.logistics_level).toFixed(2) : '-'}</dd></div>
          {transportName && <div><dt>交通设施</dt><dd>{transportName}</dd></div>}
        </dl>
      </div>
    )}
    </div>
  );
}
