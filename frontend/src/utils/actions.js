export function buildActionArrows(units) {
  const arrows = [];
  (units || []).forEach((u) => {
    const from = u.cell_id || u.cell;
    if (!from) return;
    if (u._march_target) {
      const path = u._march_path || []
      const pathIndex = u._march_path_index ?? 0
      if (path.length > 0) {
        const pathToShow = [from, ...path.slice(pathIndex)]
        for (let i = 0; i < pathToShow.length - 1; i++) {
          arrows.push({ from: pathToShow[i], to: pathToShow[i + 1], type: 'march', party: u.party })
        }
      } else {
        arrows.push({ from, to: u._march_target, type: 'march', party: u.party })
      }
    }
    if (u._attack_target) {
      arrows.push({ from, to: u._attack_target, type: 'attack', party: u.party });
    }
    if (u._retreat_target) {
      arrows.push({ from, to: u._retreat_target, type: 'retreat', party: u.party });
    }
  });
  return arrows;
}

/** 按可见格子过滤箭头（玩家界面使用，仅显示 from 和 to 均可见的箭头） */
export function filterArrowsByVisibility(arrows, visibleCellIds) {
  if (!arrows || arrows.length === 0) return arrows;
  const visible = visibleCellIds instanceof Set ? visibleCellIds : new Set(visibleCellIds || []);
  if (visible.size === 0) return arrows;
  return arrows.filter((a) => a.from && a.to && visible.has(a.from) && visible.has(a.to));
}

/** 从起点和途径点列表生成多段行军路线箭头 */
export function buildMarchRouteArrows(startCellId, waypoints, party) {
  if (!startCellId || !waypoints || waypoints.length === 0) return [];
  const path = [startCellId, ...waypoints];
  const arrows = [];
  for (let i = 0; i < path.length - 1; i++) {
    arrows.push({ from: path[i], to: path[i + 1], type: 'march', party });
  }
  return arrows;
}
