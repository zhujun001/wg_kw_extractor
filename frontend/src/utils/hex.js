/**
 * odd-r 六边形坐标转像素（pointy-top，尖角朝上）
 * 奇行相对偶行右移半格，使每个六边形恰有 6 个邻格
 * 与后端 wargame/commands._get_hex_neighbors 一致
 */
const SQRT3 = Math.sqrt(3);

export function hexToPixel(row, col, size = 24) {
  const width = SQRT3 * size;
  const height = 2 * size;
  // odd-r: 奇行 (row%2===1) 右移 width/2
  const x = width * (col + 0.5 + (row % 2) * 0.5);
  const y = row * (height * 0.75);
  return { x, y };
}

/** pointy-top 六边形顶点（尖角朝上，从顶部顶点起顺时针） */
export function getHexPoints(cx, cy, size = 24) {
  const points = [];
  for (let i = 0; i < 6; i++) {
    const angle = Math.PI / 2 - (Math.PI / 3) * i;
    points.push({
      x: cx + size * Math.cos(angle),
      y: cy - size * Math.sin(angle),
    });
  }
  return points;
}

export function parseCellId(cellId) {
  const parts = String(cellId).split(',');
  const row = parseInt(parts[0], 10);
  const col = parseInt(parts[1], 10);
  return isNaN(row) || isNaN(col) ? null : { row, col };
}

/** odd-r 六边形邻居（与后端 _get_hex_neighbors 一致） */
export function getHexNeighbors(row, col) {
  if (row % 2 === 0) {
    return [
      [row - 1, col - 1], [row - 1, col],
      [row, col - 1], [row, col + 1],
      [row + 1, col - 1], [row + 1, col],
    ];
  }
  return [
    [row - 1, col], [row - 1, col + 1],
    [row, col - 1], [row, col + 1],
    [row + 1, col], [row + 1, col + 1],
  ];
}

/** 获取六边形邻居的 cellId 列表 */
export function getHexNeighborIds(row, col) {
  return getHexNeighbors(row, col).map(([r, c]) => `${r},${c}`)
}

export function getAdjacentCellIds(cellId, cells) {
  const p = parseCellId(cellId);
  if (!p) return [];
  const neighbors = getHexNeighbors(p.row, p.col);
  const ids = neighbors.map(([r, c]) => `${r},${c}`);
  return ids.filter((id) => cells && cells[id]);
}

/** odd-r 转立方体坐标 */
function oddRToCube(row, col) {
  const q = col - Math.floor((row - (row & 1)) / 2);
  return [q, -q - row, row];
}

/** 六边形距离（odd-r 布局，与后端 _cell_distance grid_type=hex 一致） */
export function getHexDistance(cellId1, cellId2) {
  const p1 = parseCellId(cellId1);
  const p2 = parseCellId(cellId2);
  if (!p1 || !p2) return Infinity;
  const [x1, y1, z1] = oddRToCube(p1.row, p1.col);
  const [x2, y2, z2] = oddRToCube(p2.row, p2.col);
  return (Math.abs(x1 - x2) + Math.abs(y1 - y2) + Math.abs(z1 - z2)) / 2;
}

/** 单位类型对应的行军速度（格/回合，与 api.py base_speeds 一致） */
const MARCH_SPEEDS = {
  infantry: 2,
  mechanized_infantry: 4,
  tank: 5,
  special_forces: 3,
  artillery: 2,
  drone: 0,
  air_defense: 3,
  electronic_warfare: 3,
};

/** 单位作战半径（格数，与后端 commands._get_unit_combat_radius 一致） */
const COMBAT_RADII = {
  artillery: 7.5,
  drone: 3.75,
  air_defense: 4,
  electronic_warfare: 6,
};

/** 客户端计算可侦察格子（后端未返回时 fallback）：无人机=作战半径内，其他=相邻格 */
export function getScoutableCellsFallback(unit, cells) {
  if (!cells || !unit) return [];
  const from = unit.cell_id || unit.cell;
  if (!from) return [];
  const isDrone = (unit.type || '').toLowerCase() === 'drone';
  if (isDrone) {
    const radius = COMBAT_RADII.drone ?? 4;
    const result = [];
    for (const cid of Object.keys(cells)) {
      if (cid === from) continue;
      if (getHexDistance(from, cid) <= radius) result.push(cid);
    }
    return result;
  }
  return getAdjacentCellIds(from, cells);
}

/** 从指定格子出发、在行军速度范围内的可达格（排除敌方占据格） */
export function getReachableFromCell(fromCellId, unitType, cells, enemyCellIds, maxDistance) {
  if (!cells || !fromCellId) return [];
  const speed = maxDistance != null ? maxDistance : (MARCH_SPEEDS[unitType] ?? 2);
  if (speed <= 0) return [];
  const enemySet = enemyCellIds instanceof Set ? enemyCellIds : new Set(enemyCellIds || []);
  const result = [];
  for (const cid of Object.keys(cells)) {
    if (cid === fromCellId) continue;
    if (enemySet.has(cid)) continue;
    const dist = getHexDistance(fromCellId, cid);
    if (dist <= speed) result.push(cid);
  }
  return result;
}
