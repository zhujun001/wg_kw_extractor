"""
战场迷雾与情报模型
实现各阵营情报视图及更新规则
"""

import random
from typing import Any, Dict, List, Optional, Set, Tuple

# 信息可见性等级
INTEL_UNKNOWN = "unknown"
INTEL_SPECULATION = "speculation"
INTEL_APPROX_AREA = "approx_area"
INTEL_ESTIMATE = "estimate"
INTEL_PRECISE = "precise"

_UNSTABLE_STATUSES = {"retreating"}


class IntelView:
    """单阵营情报视图"""

    def __init__(self, side: str):
        self.side = side
        self.cell_intel: Dict[str, str] = {}  # cell_id -> intel_level
        self.unit_intel: Dict[str, Any] = {}  # unit_id -> true_data or estimate
        self.unit_estimate_delay: Dict[str, int] = {}  # unit_id -> rounds_since_last_sync

    def get_cell_intel_level(self, cell_id: str) -> str:
        return self.cell_intel.get(cell_id, INTEL_UNKNOWN)

    def set_cell_intel(self, cell_id: str, level: str) -> None:
        self.cell_intel[cell_id] = level

    def get_unit_estimate(
        self, unit_id: str, real_unit: Optional[Dict], is_own: bool
    ) -> Optional[Dict[str, Any]]:
        if real_unit is None:
            cached = self.unit_intel.get(unit_id)
            if isinstance(cached, dict):
                return cached.get("data") or cached.get("estimate")
            return None
        if is_own and real_unit.get("status") in _UNSTABLE_STATUSES:
            return self._make_estimate(real_unit)
        return real_unit

    def _make_estimate(self, unit: Dict, noise: float = 0.1) -> Dict[str, Any]:
        """为交战中/撤退中己方单位生成估计值（带噪声）"""
        est = unit.copy()
        org = float(unit.get("organization_level", unit.get("organization", 0.5)))
        mor = float(unit.get("morale", 0.5))
        est["organization_level"] = max(0, min(1, org + random.uniform(-noise, noise)))
        est["morale"] = max(0, min(1, mor + random.uniform(-noise, noise)))
        est["_is_estimate"] = True
        return est

    def update_unit_estimate(self, unit_id: str, estimate: Dict, is_own: bool) -> None:
        if is_own and estimate.get("status") in _UNSTABLE_STATUSES:
            self.unit_intel[unit_id] = {"estimate": estimate, "is_estimate": True}
        else:
            self.unit_intel[unit_id] = {"data": estimate, "is_estimate": False}

    def update_from_recon(self, cell_ids: Set[str], level: str = INTEL_APPROX_AREA) -> None:
        for cid in cell_ids:
            current = self.cell_intel.get(cid, INTEL_UNKNOWN)
            if current == INTEL_UNKNOWN or current == INTEL_SPECULATION:
                self.cell_intel[cid] = level

    def update_from_combat(
        self, cell_ids: Set[str], unit_ids: Set[str], units_data: Dict[str, Dict]
    ) -> None:
        for cid in cell_ids:
            current = self.cell_intel.get(cid, INTEL_UNKNOWN)
            if current in (INTEL_UNKNOWN, INTEL_SPECULATION, INTEL_APPROX_AREA):
                self.cell_intel[cid] = INTEL_ESTIMATE
        for uid in unit_ids:
            if uid in units_data:
                self.unit_intel[uid] = {"data": units_data[uid], "is_estimate": True}


def _cell_id(row: int, col: int) -> str:
    return f"{row},{col}"


def _parse_cell_id(cell_id: str) -> Tuple[Optional[int], Optional[int]]:
    """解析 cell_id 为 (row, col)，与 commands 模块 odd-r 逻辑一致"""
    parts = cell_id.split(",")
    if len(parts) != 2:
        return None, None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None, None


def _get_hex_neighbors(r: int, c: int) -> List[Tuple[int, int]]:
    """odd-r 六边形：返回 (r,c) 的 6 个邻居坐标，与 commands 一致"""
    if r % 2 == 0:
        return [
            (r - 1, c - 1), (r - 1, c),
            (r, c - 1), (r, c + 1),
            (r + 1, c - 1), (r + 1, c),
        ]
    return [
        (r - 1, c), (r - 1, c + 1),
        (r, c - 1), (r, c + 1),
        (r + 1, c), (r + 1, c + 1),
    ]


def _get_adjacent_cell_ids(
    cell_id: str, cells: Dict[str, Dict], grid_type: str = "hex"
) -> Set[str]:
    """返回 cell_id 的相邻且存在于 cells 中的格子 id 集合"""
    r, c = _parse_cell_id(cell_id)
    if r is None or c is None:
        return set()
    if grid_type == "hex":
        neighbor_coords = _get_hex_neighbors(r, c)
    else:
        neighbor_coords = [
            (r + dr, c + dc)
            for dr in (-1, 0, 1) for dc in (-1, 0, 1)
            if (dr, dc) != (0, 0)
        ]
    result = set()
    for nr, nc in neighbor_coords:
        nid = _cell_id(nr, nc)
        if nid in cells:
            result.add(nid)
    return result


def _unit_id(unit: Dict) -> str:
    return unit.get("id") or unit.get("name") or id(unit)


def get_visible_units(
    side: str,
    round_num: int,
    grid: List[List[Dict]],
    views: Dict[str, IntelView],
    all_units_by_cell: Dict[str, List[Dict]],
    unit_ownership: Dict[str, str],
    *,
    cells: Optional[Dict[str, Dict]] = None,
    grid_type: str = "hex",
) -> Dict[str, Any]:
    """返回某阵营当前可见的己方与敌方单位列表。
    若某格有敌军且己方单位在相邻格（战斗接触），则该格视为可侦察到（至少 approx_area）。
    """
    view = views.get(side)
    if view is None:
        return {"own": [], "enemy": [], "own_estimates": []}
    cells = cells or {}
    own = []
    enemy = []
    own_estimates = []

    def _effective_intel_level(cell_id: str, has_enemy: bool) -> str:
        level = view.get_cell_intel_level(cell_id)
        if has_enemy and level in (INTEL_UNKNOWN, INTEL_SPECULATION) and cells:
            adj = _get_adjacent_cell_ids(cell_id, cells, grid_type)
            for aid in adj:
                for u in all_units_by_cell.get(aid, []):
                    if unit_ownership.get(u.get("_uid") or _unit_id(u), u.get("party")) == side:
                        return INTEL_APPROX_AREA
        return level

    for cell_id, units in all_units_by_cell.items():
        has_enemy = any(unit_ownership.get(u.get("_uid") or _unit_id(u), u.get("party")) != side for u in units)
        level = _effective_intel_level(cell_id, has_enemy)
        for u in units:
            uid = u.get("_uid") or _unit_id(u)
            is_own = unit_ownership.get(uid, u.get("party")) == side
            if is_own:
                est = view.get_unit_estimate(uid, u, is_own)
                if est:
                    rec = {**est, "cell_id": cell_id}
                    if est.get("_is_estimate"):
                        own_estimates.append(rec)
                    else:
                        own.append(rec)
            else:
                if level in (INTEL_UNKNOWN, INTEL_SPECULATION):
                    continue
                est = view.get_unit_estimate(uid, u, False)
                if est is None and level in (INTEL_APPROX_AREA, INTEL_ESTIMATE):
                    est = {"cell_id": cell_id, "type": "unknown", "strength_estimate": "?"}
                if est and isinstance(est, dict):
                    enemy.append({**est, "cell_id": cell_id})
    return {"own": own, "enemy": enemy, "own_estimates": own_estimates}


def get_unit_estimate(
    side: str,
    unit_id: str,
    real_units: Dict[str, Dict],
    unit_ownership: Dict[str, str],
    views: Dict[str, IntelView],
) -> Optional[Dict[str, Any]]:
    """返回某阵营对该 unit 的情报"""
    view = views.get(side)
    if view is None:
        return real_units.get(unit_id)
    real = real_units.get(unit_id)
    is_own = unit_ownership.get(unit_id, real.get("party") if real else "") == side
    return view.get_unit_estimate(unit_id, real, is_own)


def get_cell_intel_level(side: str, cell_id: str, views: Dict[str, IntelView]) -> str:
    """返回某阵营对某格的情报等级"""
    view = views.get(side)
    if view is None:
        return INTEL_UNKNOWN
    return view.get_cell_intel_level(cell_id)


def update_intel(
    views: Dict[str, IntelView],
    recon_results: Optional[Dict[str, Set[str]]] = None,
    combat_results: Optional[Dict[str, Any]] = None,
    round_num: int = 0,
) -> None:
    """根据本回合侦察与战斗接触更新各阵营情报视图"""
    recon_results = recon_results or {}
    combat_results = combat_results or {}
    for side, cells in recon_results.items():
        v = views.get(side)
        if v:
            v.update_from_recon(cells)
    for side, data in combat_results.items():
        v = views.get(side)
        if v:
            cells = data.get("cell_ids", set())
            uids = data.get("unit_ids", set())
            units = data.get("units_data", {})
            v.update_from_combat(cells, uids, units)
