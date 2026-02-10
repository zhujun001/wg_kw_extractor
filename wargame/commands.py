"""
参谋指令模块
实现 8 种参谋可下达的指令及前置条件验证
"""

import json
import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Set, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from .session import WargameSession

from .unit_stats import get_effective_march_speed
from .damage import apply_damage

# 无效状态（单位不存在或已被摧毁）
INVALID_UNIT_STATUSES = {"destroyed", "combat_incapable"}

# 行军进入敌军占据格点时的额外损伤惩罚（0~1）
MARCH_INTO_ENEMY_PENALTY = 0.2

# 各指令的前置条件状态映射
STANDBY_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "reorganizing", "advance_scouting"
}  # 除了 destroyed, retreating

DEFEND_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "attacking", "reorganizing", "advance_scouting"
}  # 除了 destroyed, retreating, marching（行军途中不能转为防御）

FORTIFY_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "reorganizing", "advance_scouting"
}  # 除了 destroyed, retreating

MARCH_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "reorganizing", "advance_scouting"
}  # 除了 destroyed, retreating

ATTACK_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "reorganizing", "advance_scouting"
}  # 除了 destroyed, retreating

REORGANIZE_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "advance_scouting"
}  # 除了 destroyed, retreating

RETREAT_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "reorganizing", "advance_scouting", "retreating"
}  # 除了 destroyed

SCOUT_ALLOWED_STATUSES = {
    "ready_for_combat", "defending", "constructing_fortifications",
    "marching", "attacking", "reorganizing", "advance_scouting"
}  # 除了 destroyed, retreating

# 撤退惩罚常量
RETREAT_ORGANIZATION_PENALTY = 0.1  # 组织度降低 10%
RETREAT_MORALE_PENALTY = 0.15  # 士气降低 15%
RETREAT_SUPPLY_PENALTY = 0.5  # 补给减少 50%


@dataclass
class CommandResult:
    """指令执行结果"""
    success: bool
    message: str
    unit_id: str = ""
    old_status: str = ""
    new_status: str = ""
    effects: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _get_unit(session: "WargameSession", unit_id: str) -> Optional[Dict]:
    """根据 unit_id 或 name 获取单位（支持 id 或中文名称如「二连」）"""
    u = session._real_units.get(unit_id)
    if u is not None:
        return u
    for uid, unit in session._real_units.items():
        if unit.get("name") == unit_id or unit.get("id") == unit_id:
            return unit
    return None


def _get_unit_cell_id(session: "WargameSession", unit_id: str) -> Optional[str]:
    """获取单位所在格子的 cell_id（按 unit_id 查找，重名时可能不准确）"""
    for cid, units in session._all_units_by_cell.items():
        for u in units:
            if u.get("_uid") == unit_id or u.get("name") == unit_id:
                return cid
    return None


def _get_cell_id_for_unit(session: "WargameSession", unit: Dict) -> Optional[str]:
    """按单位对象查找所在格子（用于重名单位场景）"""
    for cid, units in session._all_units_by_cell.items():
        for u in units:
            if u is unit:
                return cid
    return None


def _parse_cell_id(cell_id: str) -> tuple:
    """解析 cell_id 为 (row, col)"""
    parts = cell_id.split(",")
    if len(parts) != 2:
        return None, None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None, None


def _odd_r_to_cube(r: int, c: int) -> Tuple[int, int, int]:
    """odd-r 六边形坐标转立方体坐标（与前端 hex.js 一致）"""
    q = c - (r - (r & 1)) // 2
    x, z, y = q, r, -q - r
    return x, y, z


def _hex_distance_cube(x1: int, y1: int, z1: int, x2: int, y2: int, z2: int) -> int:
    """立方体坐标系下的六边形距离"""
    return (abs(x1 - x2) + abs(y1 - y2) + abs(z1 - z2)) // 2


def _cell_distance(
    cell1: str, cell2: str, grid_type: str = "square"
) -> float:
    """
    计算两个格子之间的距离。
    grid_type='hex' 时使用六边形距离（odd-r 布局，与前端一致）；
    grid_type='square' 时使用曼哈顿距离。
    """
    r1, c1 = _parse_cell_id(cell1)
    r2, c2 = _parse_cell_id(cell2)
    if r1 is None or r2 is None:
        return float("inf")
    if grid_type == "hex":
        x1, y1, z1 = _odd_r_to_cube(r1, c1)
        x2, y2, z2 = _odd_r_to_cube(r2, c2)
        return float(_hex_distance_cube(x1, y1, z1, x2, y2, z2))
    return abs(r1 - r2) + abs(c1 - c2)


def march_rounds_required(
    distance: float, march_speed: float, time_per_round: float = 1.0
) -> int:
    """
    行军所需回合数：max(1, int(距离 / 行军速度 / 每回合时间))
    当行军速度或每回合时间为 0 时返回 1。
    """
    if not march_speed or not time_per_round:
        return 1
    raw = distance / march_speed / time_per_round
    return max(1, int(raw))


def _get_hex_neighbors(r: int, c: int) -> List[Tuple[int, int]]:
    """odd-r 六边形：返回 (r,c) 的 6 个邻居坐标"""
    if r % 2 == 0:  # 偶行
        return [
            (r - 1, c - 1), (r - 1, c),
            (r, c - 1), (r, c + 1),
            (r + 1, c - 1), (r + 1, c),
        ]
    else:  # 奇行
        return [
            (r - 1, c), (r - 1, c + 1),
            (r, c - 1), (r, c + 1),
            (r + 1, c), (r + 1, c + 1),
        ]


def _is_adjacent_hex(cell1: str, cell2: str) -> bool:
    """判断两个格子在六边形拓扑下是否相邻（6 邻）"""
    r1, c1 = _parse_cell_id(cell1)
    r2, c2 = _parse_cell_id(cell2)
    if r1 is None or r2 is None:
        return False
    neighbors = _get_hex_neighbors(r1, c1)
    return (r2, c2) in neighbors


def _is_adjacent(
    cell1: str, cell2: str, session: Optional["WargameSession"] = None
) -> bool:
    """判断两个格子是否相邻。session 为 None 或 grid_type 非 hex 时按正方形 8 邻"""
    r1, c1 = _parse_cell_id(cell1)
    r2, c2 = _parse_cell_id(cell2)
    if r1 is None or r2 is None:
        return False
    if session and getattr(session, "grid_type", None) == "hex":
        return _is_adjacent_hex(cell1, cell2)
    return abs(r1 - r2) <= 1 and abs(c1 - c2) <= 1


def _get_adjacent_cell_ids(cell_id: str, session: "WargameSession") -> Set[str]:
    """返回 cell_id 的相邻且存在于地图中的格子 id 集合"""
    r, c = _parse_cell_id(cell_id)
    if r is None:
        return set()
    if getattr(session, "grid_type", None) == "hex":
        neighbor_coords = _get_hex_neighbors(r, c)
    else:
        neighbor_coords = [
            (r + dr, c + dc)
            for dr in (-1, 0, 1) for dc in (-1, 0, 1)
            if (dr, dc) != (0, 0)
        ]
    result = set()
    for nr, nc in neighbor_coords:
        nid = f"{nr},{nc}"
        if nid in session.cells:
            result.add(nid)
    return result


def _count_attack_directions(
    session: "WargameSession", attackers: List[Dict], target_cell: str
) -> int:
    """
    统计攻击 target_cell 的 attackers 来自多少个不同的相邻格子（攻击路数）。
    """
    distinct_cells: Set[str] = set()
    for atk in attackers:
        if atk.get("status") in ("destroyed", "combat_incapable", "reorganizing"):
            continue
        cell = _get_unit_cell_id(session, atk.get("_uid") or atk.get("name") or "")
        if cell and _is_adjacent(cell, target_cell, session):
            distinct_cells.add(cell)
    return len(distinct_cells) if distinct_cells else 1


def _is_cell_occupied_by_enemy(
    session: "WargameSession", cell_id: str, side: str
) -> bool:
    """检查格子是否被敌方有效占领"""
    enemy_side = session.defender_side if side == session.attacker_side else session.attacker_side
    return session._has_valid_occupier(cell_id, enemy_side)


def _is_cell_occupied_by_own(
    session: "WargameSession", cell_id: str, side: str
) -> bool:
    """检查格子是否被己方有效占领"""
    return session._has_valid_occupier(cell_id, side)


def _get_unit_combat_radius(unit: Dict) -> float:
    """获取单位的作战半径（格数）"""
    # 从 unit_type_base_stats 读取或使用默认值
    unit_type = unit.get("type", "infantry")
    # 炮兵 ~15km，无人机 ~7.5km，其他近战
    # 假设每格约 2km
    combat_radius_km = {
        "artillery": 15,
        "drone": 7.5,
        "air_defense": 8,
        "electronic_warfare": 12,
    }.get(unit_type, 0)
    # 转换为格数（假设每格 2km）
    return combat_radius_km / 2.0 if combat_radius_km > 0 else 1.0


def _move_unit_to_cell(
    session: "WargameSession", unit: Dict, from_cell: str, to_cell: str
) -> None:
    """将单位从一个格子移动到另一个格子（同步更新 grid、cells、_all_units_by_cell）"""
    r1, c1 = _parse_cell_id(from_cell)
    r2, c2 = _parse_cell_id(to_cell)

    def _remove_from_units(units: list) -> list:
        # 使用对象身份移除，避免重名单位误删
        return [u for u in units if u is not unit]

    # 从原格子移除
    if from_cell in session._all_units_by_cell:
        session._all_units_by_cell[from_cell] = _remove_from_units(
            session._all_units_by_cell[from_cell]
        )
        if not session._all_units_by_cell[from_cell]:
            del session._all_units_by_cell[from_cell]

    if from_cell in session.cells:
        session.cells[from_cell]["units"] = _remove_from_units(
            session.cells[from_cell].get("units", [])
        )

    # 同步更新 session.grid（导出使用 grid，必须保持一致）
    if r1 is not None and c1 is not None and r1 < len(session.grid) and c1 < len(session.grid[r1]):
        cell_from = session.grid[r1][c1]
        cell_from["units"] = _remove_from_units(cell_from.get("units", []))

    # 添加到目标格子（cells 为权威数据源，_all_units_by_cell 与 cells 共享引用，只 append 一次避免重复）
    cells_units = session.cells.get(to_cell, {}).get("units") if to_cell in session.cells else None
    if to_cell in session.cells:
        if "units" not in session.cells[to_cell]:
            session.cells[to_cell]["units"] = []
        cells_units = session.cells[to_cell]["units"]
        cells_units.append(unit)
    else:
        cells_units = [unit]

    if to_cell not in session._all_units_by_cell:
        session._all_units_by_cell[to_cell] = cells_units
    elif session._all_units_by_cell[to_cell] is not cells_units:
        session._all_units_by_cell[to_cell].append(unit)

    if r2 is not None and c2 is not None and r2 < len(session.grid) and c2 < len(session.grid[r2]):
        cell_to = session.grid[r2][c2]
        if "units" not in cell_to:
            cell_to["units"] = []
        if cell_to.get("units") is not cells_units:
            cell_to["units"].append(unit)


# =============================================================================
# 8 种参谋指令实现
# =============================================================================


def order_standby(
    session: "WargameSession", side: str, unit_id: str
) -> CommandResult:
    """
    就地待命指令
    
    前置条件：部队 status 不是 [destroyed, retreating]
    效果：部队 status 变为 ready_for_combat
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status in INVALID_UNIT_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，无法执行指令",
            unit_id=unit_id,
            old_status=old_status
        )
    
    if old_status == "retreating":
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 正在撤退中，无法就地待命",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 执行指令：清除攻击目标（待命替代攻击）
    unit.pop("_attack_target", None)
    new_status = "ready_for_combat"
    unit["status"] = new_status
    
    return CommandResult(
        success=True,
        message=f"单位 {unit_id} 已就地待命",
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status
    )


def order_defend(
    session: "WargameSession", side: str, unit_id: str
) -> CommandResult:
    """
    就地防御指令
    
    前置条件：部队 status 是 [ready_for_combat, defending]
    效果：部队 status 变为 defending
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status not in DEFEND_ALLOWED_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，只有 {DEFEND_ALLOWED_STATUSES} 状态可以执行防御指令",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 执行指令：清除攻击目标（防御替代攻击）
    unit.pop("_attack_target", None)
    new_status = "defending"
    unit["status"] = new_status
    
    return CommandResult(
        success=True,
        message=f"单位 {unit_id} 已进入防御状态",
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status
    )


def order_fortify(
    session: "WargameSession", side: str, unit_id: str
) -> CommandResult:
    """
    就地构筑工事指令
    
    前置条件：部队 status 为 [ready_for_combat, constructing_fortifications, defending]
    效果：所在网格的 fortress_level 提升，部队 status 变为 constructing_fortifications
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status not in FORTIFY_ALLOWED_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，只有 {FORTIFY_ALLOWED_STATUSES} 状态可以构筑工事",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 获取单位所在格子
    cell_id = _get_unit_cell_id(session, unit_id)
    if not cell_id:
        return CommandResult(
            success=False,
            message=f"无法找到单位 {unit_id} 所在位置",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 清除攻击目标（构筑工事替代攻击）
    unit.pop("_attack_target", None)
    # 提升 fortress_level
    cell = session.cells.get(cell_id, {})
    old_fortress = cell.get("fortress_level", 0)
    new_fortress = min(1.0, old_fortress + 0.1)  # 每次提升 0.1，最大 1.0
    cell["fortress_level"] = new_fortress
    
    # 更新状态
    new_status = "constructing_fortifications"
    unit["status"] = new_status
    
    return CommandResult(
        success=True,
        message=f"单位 {unit_id} 开始构筑工事，格子 {cell_id} 的 fortress_level 从 {old_fortress:.2f} 提升到 {new_fortress:.2f}",
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status,
        effects={
            "cell_id": cell_id,
            "old_fortress_level": old_fortress,
            "new_fortress_level": new_fortress
        }
    )


def order_march(
    session: "WargameSession",
    side: str,
    unit_id: str,
    target_cell: str,
    waypoints: Optional[List[str]] = None,
) -> CommandResult:
    """
    行军指令：按途径点依次行军至终点。
    前置条件：部队 status 为 [ready_for_combat, marching]
    效果：部队 status 变为 marching，设置路径（途径点 + 终点）；到达敌占途径点或终点时遭受额外战损并改为撤退。
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status not in MARCH_ALLOWED_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，只有 {MARCH_ALLOWED_STATUSES} 状态可以行军",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 路径 = 途径点 + 终点
    way_list = list(waypoints or [])
    path = way_list + [target_cell]
    
    # 验证路径上所有格子存在
    for i, cid in enumerate(path):
        if cid not in session.cells:
            label = "途径点" if i < len(path) - 1 else "终点"
            return CommandResult(
                success=False,
                message=f"{label} {cid} 不存在",
                unit_id=unit_id,
                old_status=old_status
            )

    # 路径中不得包含敌方占据的格子
    enemy_side = (
        session.defender_side if side == session.attacker_side else session.attacker_side
    )
    for i, cid in enumerate(path):
        if session._has_valid_occupier(cid, enemy_side):
            label = "途径点" if i < len(path) - 1 else "终点"
            return CommandResult(
                success=False,
                message=f"{label} {cid} 被敌方占据，不能设为行军路线",
                unit_id=unit_id,
                old_status=old_status
            )

    # 获取单位当前位置
    current_cell = _get_unit_cell_id(session, unit_id)
    if not current_cell:
        return CommandResult(
            success=False,
            message=f"无法找到单位 {unit_id} 所在位置",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 首段：从当前位置到 path[0]
    first_target = path[0]
    grid_type = getattr(session, "grid_type", "hex")
    distance = _cell_distance(current_cell, first_target, grid_type)
    cell = session.cells.get(current_cell, {})
    transport = float(cell.get("transportation_level", 1.0))
    unit_type = unit.get("type", "infantry")
    try:
        exp = float(unit.get("experience", 0.5))
    except (TypeError, ValueError):
        exp = 0.5
    morale = float(unit.get("morale", 0.5))
    try:
        supply = float(unit.get("supplies", 1000))
    except (TypeError, ValueError):
        supply = 1000.0
    march_speed = get_effective_march_speed(
        unit_type, "marching", transport, experience=exp, morale=morale, supply=supply
    )
    time_per_round = getattr(session, "time_per_round", 1.0)
    march_rounds = march_rounds_required(distance, march_speed, time_per_round)

    unit.pop("_attack_target", None)  # 行军替代攻击
    new_status = "marching"
    unit["status"] = new_status
    unit["_march_path"] = path
    unit["_march_path_index"] = 0
    unit["_march_target"] = target_cell
    unit["_march_rounds_remaining"] = march_rounds

    msg = f"单位 {unit_id} 开始行军（途径 {path}，首段 {distance:.0f} 格，需 {march_rounds} 回合）"
    return CommandResult(
        success=True,
        message=msg,
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status,
        effects={
            "from_cell": current_cell,
            "path": path,
            "target_cell": target_cell,
            "distance": distance,
            "march_rounds": march_rounds,
        },
    )


def apply_march_progress(session: "WargameSession") -> None:
    """
    在每回合结束时更新行军部队当前所在途径点或终点：
    对每个 marching 单位扣减剩余回合数，若剩余为 0 则移动到当前目标格（途径点或终点）。
    进入敌方占据的网格时遭受额外战损并状态变为撤退（摧毁/丧失战斗力则保持）。
    若路径未走完则推进到下一段，否则结束行军。
    """
    for uid, unit in list(session._real_units.items()):
        if unit.get("status") != "marching":
            continue

        # 取当前目标格：优先使用路径模型
        path = unit.get("_march_path")
        path_index = unit.get("_march_path_index", 0)
        if path and path_index < len(path):
            target = path[path_index]
        else:
            target = unit.get("_march_target")
        if not target:
            continue

        from_cell = _get_cell_id_for_unit(session, unit) or _get_unit_cell_id(session, uid)
        if not from_cell or from_cell == target:
            # 已在目标格，直接结束本段或行军
            if path and path_index + 1 < len(path):
                unit["_march_path_index"] = path_index + 1
                _advance_to_next_leg(session, unit, target)
            else:
                _clear_march_state(unit)
                if unit.get("status") == "marching":
                    unit["status"] = "ready_for_combat"
            continue

        remaining = unit.get("_march_rounds_remaining", 1)
        remaining -= 1
        if remaining <= 0:
            # 到达当前途径点或终点
            party = unit.get("party", "")
            if session._has_enemy_occupier(target, party):
                old_number = unit.get("number", 100)
                applied = apply_damage(
                    unit, MARCH_INTO_ENEMY_PENALTY, number=old_number
                )
                unit["organization_level"] = applied["organization_level"]
                unit["morale"] = applied["morale"]
                casualty = applied.get("casualty", 0)
                unit["number"] = max(0, old_number - casualty)
                new_org = applied["organization_level"]
                new_number = unit["number"]
                if applied.get("suggested_status") == "destroyed":
                    unit["status"] = "destroyed"
                elif new_org <= 0.1 or new_number <= 10:
                    unit["status"] = "combat_incapable"
                elif applied.get("suggested_status") == "retreating":
                    # 检查是否有撤退路径
                    if not _has_valid_retreat_path(session, unit, target):
                        unit["status"] = "destroyed"
                    else:
                        unit["status"] = "retreating"
                        _clear_command_state(unit)
                        retreat_to = _get_retreat_target_for_cell(session, target, party)
                        if retreat_to:
                            unit["_retreat_target"] = retreat_to
                else:
                    unit["status"] = "retreating"
                    _clear_command_state(unit)
                    retreat_to = _get_retreat_target_for_cell(session, target, party)
                    if retreat_to:
                        unit["_retreat_target"] = retreat_to
            _move_unit_to_cell(session, unit, from_cell, target)

            # 推进到下一段或结束行军
            if path and path_index + 1 < len(path):
                unit["_march_path_index"] = path_index + 1
                _advance_to_next_leg(session, unit, target)
            else:
                _clear_march_state(unit)
                if unit.get("status") == "marching":
                    unit["status"] = "ready_for_combat"
        else:
            unit["_march_rounds_remaining"] = remaining


def _advance_to_next_leg(session: "WargameSession", unit: Dict, current_cell: str) -> None:
    """计算下一段行军的回合数并写入单位"""
    path = unit.get("_march_path", [])
    idx = unit.get("_march_path_index", 0)
    if idx >= len(path):
        return
    next_target = path[idx]
    grid_type = getattr(session, "grid_type", "hex")
    distance = _cell_distance(current_cell, next_target, grid_type)
    cell = session.cells.get(current_cell, {})
    transport = float(cell.get("transportation_level", 1.0))
    unit_type = unit.get("type", "infantry")
    try:
        exp = float(unit.get("experience", 0.5))
    except (TypeError, ValueError):
        exp = 0.5
    morale = float(unit.get("morale", 0.5))
    try:
        supply = float(unit.get("supplies", 1000))
    except (TypeError, ValueError):
        supply = 1000.0
    march_speed = get_effective_march_speed(
        unit_type, "marching", transport, experience=exp, morale=morale, supply=supply
    )
    time_per_round = getattr(session, "time_per_round", 1.0)
    rounds = march_rounds_required(distance, march_speed, time_per_round)
    unit["_march_rounds_remaining"] = rounds


def _clear_march_state(unit: Dict) -> None:
    """清除单位上的行军状态字段"""
    unit.pop("_march_path", None)
    unit.pop("_march_path_index", None)
    unit.pop("_march_target", None)
    unit.pop("_march_rounds_remaining", None)


def _clear_command_state(unit: Dict) -> None:
    """清除单位的指令相关状态（攻击目标、行军等），用于单位因战败撤退时"""
    unit.pop("_attack_target", None)
    _clear_march_state(unit)


def _has_valid_retreat_path(session: "WargameSession", unit: Dict, current_cell: str) -> bool:
    """
    检查单位是否有有效的撤退路径（至少一个相邻格非敌占）
    """
    party = unit.get("party", "")
    r, c = _parse_cell_id(current_cell)
    if r is None:
        return False

    if getattr(session, "grid_type", None) == "hex":
        neighbor_coords = _get_hex_neighbors(r, c)
    else:
        neighbor_coords = [
            (r + dr, c + dc)
            for dr in [-1, 0, 1] for dc in [-1, 0, 1]
            if (dr, dc) != (0, 0)
        ]

    for nr, nc in neighbor_coords:
        neighbor = f"{nr},{nc}"
        if neighbor not in session.cells:
            continue
        if not _is_cell_occupied_by_enemy(session, neighbor, party):
            return True
    return False


def _find_alternative_retreat_cell(
    session: "WargameSession",
    from_cell: str,
    original_target: str,
    side: str,
) -> Optional[str]:
    """
    当原撤退目标被敌方占领时，寻找替代格：与起始位置相邻、与原目标相邻、且未被敌方占领。
    """
    for cid in session.cells:
        if cid == from_cell or cid == original_target:
            continue
        if not _is_adjacent(from_cell, cid, session):
            continue
        if not _is_adjacent(original_target, cid, session):
            continue
        if _is_cell_occupied_by_enemy(session, cid, side):
            continue
        return cid
    return None


def _get_retreat_target_for_cell(
    session: "WargameSession",
    cell_id: str,
    side: str,
    prefer_friendly: bool = False,
) -> Optional[str]:
    """
    从 cell_id 所在格寻找一个可撤退的相邻格（非敌占）。
    prefer_friendly=True 时：优先撤退至有本方军队的相邻格，其次撤退至无敌方的格子。
    """
    r, c = _parse_cell_id(cell_id)
    if r is None:
        return None
    if getattr(session, "grid_type", None) == "hex":
        neighbor_coords = _get_hex_neighbors(r, c)
    else:
        neighbor_coords = [
            (r + dr, c + dc)
            for dr in (-1, 0, 1) for dc in (-1, 0, 1)
            if (dr, dc) != (0, 0)
        ]
    with_friendly: List[str] = []
    without_enemy: List[str] = []
    for nr, nc in neighbor_coords:
        nid = f"{nr},{nc}"
        if nid not in session.cells:
            continue
        if _is_cell_occupied_by_enemy(session, nid, side):
            continue
        without_enemy.append(nid)
        if prefer_friendly and session._has_valid_occupier(nid, side):
            with_friendly.append(nid)
    if prefer_friendly and with_friendly:
        return with_friendly[0]
    if without_enemy:
        return without_enemy[0]
    return None


def apply_retreat_progress(session: "WargameSession") -> None:
    """
    在每回合结束时执行撤退移动：
    撤退单位立即移动到目标格子（相邻格），然后恢复为 ready_for_combat 状态。
    若目标格已被敌方占领：尝试改撤至与起点、原目标均相邻且未被占的格；若无则判定被消灭。
    """
    for uid, unit in list(session._real_units.items()):
        if unit.get("status") != "retreating":
            continue
        target = unit.get("_retreat_target")
        from_cell = _get_cell_id_for_unit(session, unit) or _get_unit_cell_id(session, uid)
        if not from_cell:
            continue
        # 若无撤退目标（如战斗/行军进入敌格后变为撤退），尝试自动寻找相邻非敌格
        if not target:
            side = unit.get("party", "")
            target = _get_retreat_target_for_cell(session, from_cell, side)
            if target:
                unit["_retreat_target"] = target
            else:
                unit["status"] = "destroyed"
                continue
        if not from_cell or from_cell == target:
            # 已在目标格或无当前位置
            unit.pop("_retreat_target", None)
            if unit.get("status") == "retreating":
                unit["status"] = "ready_for_combat"
            continue
        
        side = unit.get("party", "")
        # 检查目标格是否已被敌方占领
        if _is_cell_occupied_by_enemy(session, target, side):
            # 寻找替代撤退格：与起点相邻、与原目标相邻、未被敌方占领
            alt = _find_alternative_retreat_cell(session, from_cell, target, side)
            if alt:
                # 仅更新目标，下回合再向该格撤退
                unit["_retreat_target"] = alt
                continue
            else:
                # 无可用替代格，判定被消灭
                unit["status"] = "destroyed"
                unit.pop("_retreat_target", None)
                continue
        
        # 移动到撤退目标
        _move_unit_to_cell(session, unit, from_cell, target)
        unit.pop("_retreat_target", None)
        if unit.get("status") == "retreating":
            unit["status"] = "ready_for_combat"


def reset_combat_statuses(session: "WargameSession") -> None:
    """
    回合结束后，将 attacking/defending 单位重置为 ready_for_combat。
    战斗结算已完成，攻击/防御动作在本回合已生效。
    """
    for unit in session._real_units.values():
        s = unit.get("status", "")
        if s in ("attacking", "defending"):
            unit["status"] = "ready_for_combat"
            unit.pop("_attack_target", None)


def order_attack(
    session: "WargameSession", side: str, unit_id: str, target_cell: str
) -> CommandResult:
    """
    攻击指令
    
    前置条件：部队 status 为 [ready_for_combat, attacking, advance_scouting, defending]
    约束：距离不能超过覆盖范围，不能攻击己方占据的网格
    效果：部队 status 变为 attacking，设置攻击目标
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status not in ATTACK_ALLOWED_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，只有 {ATTACK_ALLOWED_STATUSES} 状态可以攻击",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 验证目标格子存在
    if target_cell not in session.cells:
        return CommandResult(
            success=False,
            message=f"目标格子 {target_cell} 不存在",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 获取单位当前位置
    current_cell = _get_unit_cell_id(session, unit_id)
    if not current_cell:
        return CommandResult(
            success=False,
            message=f"无法找到单位 {unit_id} 所在位置",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 检查是否攻击己方格子
    if _is_cell_occupied_by_own(session, target_cell, side) and not _is_cell_occupied_by_enemy(session, target_cell, side):
        return CommandResult(
            success=False,
            message=f"目标格子 {target_cell} 只有己方单位，无法攻击",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 检查攻击范围
    grid_type = getattr(session, "grid_type", "hex")
    distance = _cell_distance(current_cell, target_cell, grid_type)
    combat_radius = _get_unit_combat_radius(unit)
    
    if distance > combat_radius:
        return CommandResult(
            success=False,
            message=f"目标格子 {target_cell} 距离 {distance:.0f} 格，超出单位作战半径 {combat_radius:.1f} 格",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 执行指令
    new_status = "attacking"
    unit["status"] = new_status
    unit["_attack_target"] = target_cell
    
    return CommandResult(
        success=True,
        message=f"单位 {unit_id} 开始攻击格子 {target_cell}（距离 {distance:.0f} 格）",
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status,
        effects={
            "from_cell": current_cell,
            "target_cell": target_cell,
            "distance": distance,
            "combat_radius": combat_radius
        }
    )


# 整编指令：仅 destroyed 不可整编，combat_incapable（丧失战斗力）可整编以恢复
REORGANIZE_INVALID_STATUSES = {"destroyed"}


def order_reorganize(
    session: "WargameSession", side: str, unit_id: str
) -> CommandResult:
    """
    就地整编指令
    
    前置条件：部队 status 不是 [retreating, destroyed]
    效果：部队士气、组织度和数量恢复，status 变为 reorganizing。
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status in REORGANIZE_INVALID_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，无法执行指令",
            unit_id=unit_id,
            old_status=old_status
        )
    
    if old_status == "retreating":
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 正在撤退中，无法就地整编",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 记录旧值
    old_morale = unit.get("morale", 0.5)
    old_org = unit.get("organization_level", 0.5)
    old_number = unit.get("number", 100)
    
    # 恢复属性（每回合恢复一定比例）
    # 士气恢复 0.1，组织度恢复 0.1，数量恢复 5% 或至少 +1 人（未满编时）
    new_morale = min(1.0, old_morale + 0.1)
    new_org = min(1.0, old_org + 0.1)
    auth = unit.get("authorized_number")
    new_number = max(int(old_number * 1.05), old_number + 1)  # 至少恢复 1 人，避免小单位卡住
    if auth is not None:
        new_number = min(new_number, auth)  # 不超过编制
    # 补进新人员，单位经验需要下调。下调由补进人员占比决定
    old_experience = unit.get("experience", 0.5)
    # 新补进人数
    recruited = new_number - old_number if new_number > old_number else 0
    if recruited > 0:
        # 新补进人员经验（假设为0.3，可按需要调整或参数化）
        recruited_exp = 0.3
        # 下调后经验
        # 经验大的那一方权重更大，比如新兵权重为0.7，老兵权重为1.3
        experienced_weight = 1.3  # 老兵权重
        recruited_weight = 0.7    # 新兵权重
        new_experience = (
            old_experience * old_number * experienced_weight +
            recruited * recruited_exp * recruited_weight
        ) / (old_number * experienced_weight + recruited * recruited_weight)
        unit["experience"] = new_experience
    else:
        new_experience = old_experience

    unit.pop("_attack_target", None)  # 整编替代攻击
    unit["morale"] = new_morale
    unit["organization_level"] = new_org
    unit["number"] = new_number
    
    # 更新状态
    new_status = "reorganizing"
    unit["status"] = new_status
    
    return CommandResult(
        success=True,
        message=f"单位 {unit_id} 开始整编，士气 {old_morale:.2f}→{new_morale:.2f}，组织度 {old_org:.2f}→{new_org:.2f}，人数 {old_number}→{new_number}",
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status,
        effects={
            "morale": {"old": old_morale, "new": new_morale},
            "organization_level": {"old": old_org, "new": new_org},
            "number": {"old": old_number, "new": new_number}
        }
    )


def _apply_reorganize_recovery(unit: Dict) -> None:
    """对整编中单位应用一轮恢复（人数、士气、组织度）。满编时转为 ready_for_combat。"""
    old_number = int(unit.get("number", 100))
    old_morale = float(unit.get("morale", 0.5))
    old_org = float(unit.get("organization_level", 0.5))
    auth = unit.get("authorized_number")
    new_number = max(int(old_number * 1.15), old_number + 1)
    if auth is not None:
        new_number = min(new_number, auth)
    new_morale = min(1.0, old_morale + 0.1)
    new_org = min(1.0, old_org + 0.1)
    recruited = new_number - old_number if new_number > old_number else 0
    if recruited > 0:
        old_experience = float(unit.get("experience", 0.5))
        recruited_exp = 0.3
        ew, rw = 1.3, 0.7
        unit["experience"] = (
            old_experience * old_number * ew + recruited * recruited_exp * rw
        ) / (old_number * ew + recruited * rw)
    unit["number"] = new_number
    unit["morale"] = new_morale
    unit["organization_level"] = new_org
    if auth is not None and new_number >= auth:
        unit["status"] = "ready_for_combat"

def apply_reorganize_progress(session: "WargameSession") -> None:
    """每回合推进整编中单位的恢复进度（人数、士气、组织度）。满编时转为准备战斗。"""
    for uid, unit in list(session._real_units.items()):
        if unit.get("status") != "reorganizing":
            continue
        _apply_reorganize_recovery(unit)


def order_retreat(
    session: "WargameSession", side: str, unit_id: str, target_cell: str
) -> CommandResult:
    """
    撤退指令
    
    前置条件：部队 status 不是 [destroyed]
    约束：撤退目的地必须与当前位置相邻（包括对角），且不能被敌方占据
    效果：部队 status 变为 retreating，设置撤退目标，组织度、士气、补给受损
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status in INVALID_UNIT_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，无法执行指令",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 验证目标格子存在
    if target_cell not in session.cells:
        return CommandResult(
            success=False,
            message=f"目标格子 {target_cell} 不存在",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 获取单位当前位置
    current_cell = _get_unit_cell_id(session, unit_id)
    if not current_cell:
        return CommandResult(
            success=False,
            message=f"无法找到单位 {unit_id} 所在位置",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 检查目标格子是否与当前格子相邻
    if not _is_adjacent(current_cell, target_cell, session):
        return CommandResult(
            success=False,
            message=f"撤退目标 {target_cell} 与当前位置 {current_cell} 不相邻，撤退只能到相邻格子（包括对角）",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 检查撤退目的地是否被敌方占领
    if _is_cell_occupied_by_enemy(session, target_cell, side):
        return CommandResult(
            success=False,
            message=f"撤退目的地 {target_cell} 被敌方占领，无法撤退至此",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 执行指令：清除攻击目标（撤退替代攻击）
    unit.pop("_attack_target", None)
    new_status = "retreating"
    unit["status"] = new_status
    unit["_retreat_target"] = target_cell
    
    # 撤退造成组织度、士气、补给损失（supplies 可能为字符串，需转为数值）
    try:
        old_org = float(unit.get("organization_level", 1.0))
    except (TypeError, ValueError):
        old_org = 1.0
    try:
        old_morale = float(unit.get("morale", 1.0))
    except (TypeError, ValueError):
        old_morale = 1.0
    try:
        old_supply = float(unit.get("supplies", 1000))
    except (TypeError, ValueError):
        old_supply = 1000.0

    new_org = max(0.0, old_org - RETREAT_ORGANIZATION_PENALTY)
    new_morale = max(0.0, old_morale - RETREAT_MORALE_PENALTY)
    new_supply = max(0, int(old_supply * (1 - RETREAT_SUPPLY_PENALTY)))
    
    unit["organization_level"] = new_org
    unit["morale"] = new_morale
    unit["supplies"] = new_supply
    
    grid_type = getattr(session, "grid_type", "hex")
    distance = _cell_distance(current_cell, target_cell, grid_type)
    
    return CommandResult(
        success=True,
        message=f"单位 {unit_id} 开始向 {target_cell} 撤退（距离 {distance:.0f} 格），组织度、士气、补给受损",
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status,
        effects={
            "from_cell": current_cell,
            "target_cell": target_cell,
            "distance": distance,
            "organization_penalty": old_org - new_org,
            "morale_penalty": old_morale - new_morale,
            "supply_penalty": old_supply - new_supply
        }
    )


def order_scout(
    session: "WargameSession", side: str, unit_id: str, target_cells: List[str]
) -> CommandResult:
    """
    前出侦察指令
    
    前置条件：部队 status 为 [ready_for_combat, attacking, defending, marching, advance_scouting]
    约束：非无人机单位只能侦察临近的网格
    效果：敌情收集效率提升，status 变为 advance_scouting
    """
    unit = _get_unit(session, unit_id)
    if not unit:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不存在",
            unit_id=unit_id
        )
    
    if unit.get("party") != side:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 不是己方单位",
            unit_id=unit_id
        )
    
    old_status = unit.get("status", "")
    
    if old_status not in SCOUT_ALLOWED_STATUSES:
        return CommandResult(
            success=False,
            message=f"单位 {unit_id} 状态为 {old_status}，只有 {SCOUT_ALLOWED_STATUSES} 状态可以执行侦察",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 获取单位当前位置
    current_cell = _get_unit_cell_id(session, unit_id)
    if not current_cell:
        return CommandResult(
            success=False,
            message=f"无法找到单位 {unit_id} 所在位置",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 验证目标格子
    valid_targets = []
    invalid_targets = []
    unit_type = unit.get("type", "infantry")
    is_drone = unit_type == "drone"
    
    for tc in target_cells:
        if tc not in session.cells:
            invalid_targets.append(f"{tc}(不存在)")
            continue
        
        # 非无人机单位只能侦察临近格子
        if not is_drone and not _is_adjacent(current_cell, tc, session):
            invalid_targets.append(f"{tc}(超出范围)")
            continue
        
        valid_targets.append(tc)
    
    if not valid_targets:
        return CommandResult(
            success=False,
            message=f"没有有效的侦察目标。无效目标: {invalid_targets}",
            unit_id=unit_id,
            old_status=old_status
        )
    
    # 执行指令 - 更新情报视图（目标格 + 每个目标格的相邻格）
    recon_cells = set(valid_targets)
    for tc in valid_targets:
        recon_cells.update(_get_adjacent_cell_ids(tc, session))
    session.update_intel_view(recon_results={side: recon_cells})
    
    unit.pop("_attack_target", None)  # 侦察替代攻击
    # 更新状态
    new_status = "advance_scouting"
    unit["status"] = new_status
    unit["_scout_targets"] = valid_targets
    
    result_msg = f"单位 {unit_id} 开始侦察 {valid_targets}"
    if invalid_targets:
        result_msg += f"，以下目标无效: {invalid_targets}"
    
    return CommandResult(
        success=True,
        message=result_msg,
        unit_id=unit_id,
        old_status=old_status,
        new_status=new_status,
        effects={
            "from_cell": current_cell,
            "scout_targets": valid_targets,
            "invalid_targets": invalid_targets
        }
    )


# =============================================================================
# 指令分发器
# =============================================================================

COMMAND_MAP = {
    "standby": order_standby,
    "defend": order_defend,
    "fortify": order_fortify,
    "march": order_march,
    "attack": order_attack,
    "reorganize": order_reorganize,
    "retreat": order_retreat,
    "scout": order_scout,
}


def execute_command(
    session: "WargameSession",
    side: str,
    command_type: str,
    unit_id: str,
    **kwargs
) -> CommandResult:
    """
    统一指令执行入口
    
    Args:
        session: 推演会话
        side: 阵营 ("red" 或 "blue")
        command_type: 指令类型
        unit_id: 单位 ID
        **kwargs: 指令特定参数（如 target_cell, target_cells）
    
    Returns:
        CommandResult: 指令执行结果
    """
    if command_type not in COMMAND_MAP:
        return CommandResult(
            success=False,
            message=f"未知指令类型: {command_type}，可用指令: {list(COMMAND_MAP.keys())}",
            unit_id=unit_id
        )
    
    command_func = COMMAND_MAP[command_type]
    
    # 根据指令类型传递参数
    if command_type == "march":
        target_cell = kwargs.get("target_cell", "")
        waypoints = kwargs.get("waypoints") or []
        return command_func(session, side, unit_id, target_cell, waypoints=waypoints)
    elif command_type in ("attack", "retreat"):
        target_cell = kwargs.get("target_cell", "")
        return command_func(session, side, unit_id, target_cell)
    elif command_type == "scout":
        target_cells = kwargs.get("target_cells", [])
        if isinstance(target_cells, str):
            target_cells = [target_cells]
        return command_func(session, side, unit_id, target_cells)
    else:
        return command_func(session, side, unit_id)
