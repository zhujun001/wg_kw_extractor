"""
补给与后勤模块
实现每回合补给消耗、本方控制区补给补充、后勤等级更新、
补给不足自动撤退、补给为0时单位衰减
"""

import math
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

from .unit_stats import get_unit_base_stats

if TYPE_CHECKING:
    from .session import WargameSession

# 后勤等级：被攻击时下降 10%，未受攻击时恢复 20%
LOGISTICS_DEGRADATION_RATE = 0.1
LOGISTICS_RECOVERY_RATE = 0.2

# 补给为 0 时人数每回合衰减 10%
SUPPLY_ZERO_DECAY_RATE = 0.1

# 格子补给池基准：1 支坦克满消耗（进攻）
REFERENCE_SUPPLY = 150

# 各状态补给消耗系数
SUPPLY_STATUS_MULTIPLIERS = {
    "attacking": 1.0,
    "defending": 0.5,  # 未被攻击时
    "defending_attacked": 0.8,  # 被攻击时
    "marching": 0.6,
    "retreating": 0.4,
    "constructing_fortifications": 0.6,
    "advance_scouting": 0.5,
    "reorganizing": 0.3,
    "ready_for_combat": 0.2,
    "standby": 0.2,
    "destroyed": 0.0,
    "combat_incapable": 0.1,
}
_DEFAULT_MULTIPLIER = 0.3  # destroyed, combat_incapable 等


def get_supply_consumption(
    unit: Dict[str, Any],
    status: Optional[str] = None,
    cell_was_attacked: bool = False,
) -> float:
    """
    计算单位单回合补给消耗量
    
    Args:
        unit: 单位字典
        status: 单位状态，不传则用 unit.get("status")
        cell_was_attacked: 单位所在格本回合是否被攻击（仅对 defending 有效）
    
    Returns:
        本回合消耗的补给量
    """
    status = status or unit.get("status", "ready_for_combat")
    unit_type = unit.get("type", "infantry")
    stats = get_unit_base_stats(unit_type)
    base_consumption = float(stats.get("supply_consumption", 50))
    
    number = float(unit.get("number", 100))
    auth = unit.get("authorized_number", 100)
    if auth is None or auth <= 0:
        auth = 100
    scale = number / max(1, auth)
    
    if status == "defending":
        mult = (
            SUPPLY_STATUS_MULTIPLIERS["defending_attacked"]
            if cell_was_attacked
            else SUPPLY_STATUS_MULTIPLIERS["defending"]
        )
    else:
        mult = SUPPLY_STATUS_MULTIPLIERS.get(
            status, SUPPLY_STATUS_MULTIPLIERS.get("ready_for_combat", _DEFAULT_MULTIPLIER)
        )
    
    return base_consumption * scale * mult


def _get_unit_supplies(unit: Dict[str, Any]) -> float:
    """安全获取单位当前补给"""
    try:
        v = unit.get("supplies", unit.get("supply", 1000))
        return float(v) if v is not None else 1000.0
    except (TypeError, ValueError):
        return 1000.0


def _set_unit_supplies(unit: Dict[str, Any], value: float) -> None:
    """设置单位补给"""
    unit["supplies"] = max(0, int(value))


def apply_supply_consumption(
    session: "WargameSession",
    attacked_cells: Optional[Set[str]] = None,
) -> None:
    """对所有单位扣减本回合补给消耗"""
    attacked = attacked_cells or set()
    
    for uid, unit in list(session._real_units.items()):
        if unit.get("status") in ("destroyed",):
            continue
        
        cell_id = None
        for cid, units in session._all_units_by_cell.items():
            for u in units:
                if u is unit:
                    cell_id = cid
                    break
            if cell_id:
                break
        
        cell_was_attacked = cell_id in attacked if cell_id else False
        consumption = get_supply_consumption(unit, cell_was_attacked=cell_was_attacked)
        current = _get_unit_supplies(unit)
        _set_unit_supplies(unit, current - consumption)


def apply_supply_replenishment(
    session: "WargameSession",
    attacked_cells: Optional[Set[str]] = None,
) -> None:
    """
    本方控制区内单位补充补给。
    同格多单位时，以当前消耗量为权重分配该格补给池。
    """
    attacked = attacked_cells or set()
    
    for cell_id, units in list(session._all_units_by_cell.items()):
        cell = session.cells.get(cell_id, {})
        logistics = float(cell.get("logistics_level", 0.5))
        cell_pool = logistics * REFERENCE_SUPPLY
        
        # 判断格子被哪方控制：有本方有效单位且无敌方
        controlling_side = None
        if session._has_valid_occupier(cell_id, session.attacker_side) and not session._has_enemy_occupier(
            cell_id, session.attacker_side
        ):
            controlling_side = session.attacker_side
        elif session._has_valid_occupier(cell_id, session.defender_side) and not session._has_enemy_occupier(
            cell_id, session.defender_side
        ):
            controlling_side = session.defender_side
        
        if not controlling_side:
            continue
        
        friendly = [
            u
            for u in units
            if u.get("party") == controlling_side and u.get("status") not in ("destroyed",)
        ]
        if not friendly:
            continue
        
        cell_was_attacked = cell_id in attacked
        consumptions = [
            get_supply_consumption(u, cell_was_attacked=cell_was_attacked)
            for u in friendly
        ]
        total_weight = sum(consumptions)
        if total_weight <= 0:
            continue
        
        for u, cons in zip(friendly, consumptions):
            share = cell_pool * (cons / total_weight)
            current = _get_unit_supplies(u)
            _set_unit_supplies(u, current + share)


def apply_logistics_level_update(
    session: "WargameSession",
    attacked_cells: Optional[Set[str]] = None,
) -> None:
    """更新格子后勤等级：被攻击降 10%，未受攻击恢复 20%（上限为开局值）"""
    attacked = attacked_cells or set()
    
    for cell_id, cell in session.cells.items():
        current = float(cell.get("logistics_level", 0.5))
        max_val = float(cell.get("logistics_level_max", current))
        
        if cell_id in attacked:
            new_val = max(0, current * (1 - LOGISTICS_DEGRADATION_RATE))
        else:
            new_val = min(max_val, current + LOGISTICS_RECOVERY_RATE)
        
        cell["logistics_level"] = new_val


def check_auto_retreat(
    session: "WargameSession",
    attacked_cells: Optional[set] = None,
) -> None:
    """
    补给不足 1 回合撤退用量的部队自动撤退（若有撤退路径）。
    仅对处于被攻击地区的单位触发。
    """
    from .commands import (
        _clear_command_state,
        _get_cell_id_for_unit,
        _get_retreat_target_for_cell,
        _get_unit_cell_id,
    )
    
    attacked = attacked_cells or set()
    
    for uid, unit in list(session._real_units.items()):
        if unit.get("status") in ("retreating", "destroyed"):
            continue
        
        from_cell = _get_cell_id_for_unit(session, unit) or _get_unit_cell_id(session, uid)
        if not from_cell or from_cell not in attacked:
            continue
        
        retreat_consumption = get_supply_consumption(
            unit, status="retreating", cell_was_attacked=False
        )
        current = _get_unit_supplies(unit)
        if current >= retreat_consumption:
            continue
        
        party = unit.get("party", "")
        target = _get_retreat_target_for_cell(session, from_cell, party)
        if not target:
            continue
        
        unit["status"] = "retreating"
        unit["_retreat_target"] = target
        _clear_command_state(unit)


def apply_supply_zero_decay(session: "WargameSession") -> None:
    """
    补给为 0 的单位：设为 combat_incapable，人数每回合衰减 10% 直至 0
    """
    for uid, unit in list(session._real_units.items()):
        current = _get_unit_supplies(unit)
        if current > 0:
            continue
        
        unit["status"] = "combat_incapable"
        number = int(unit.get("number", 0))
        if number <= 0:
            unit["status"] = "destroyed"
            continue
        
        decay = max(1, math.ceil(number * SUPPLY_ZERO_DECAY_RATE))
        new_number = max(0, number - decay)
        unit["number"] = new_number
        if new_number <= 0:
            unit["status"] = "destroyed"


def apply_org_morale_recovery(
    session: "WargameSession",
    combat_participants: Optional[Set[str]] = None,
) -> None:
    """
    每回合非参战单位按状态恢复组织度和士气。
    参战单位（本回合参与进攻或防守）不恢复。
    - 非战斗状态（排除消灭、撤退、行军）：+0.06 组织度，+0.04 士气
    - 行军：+0.04 组织度，+0.02 士气
    - 撤退：+0.02 组织度，+0.02 士气
    - 消灭：不恢复
    """
    participants = combat_participants or set()
    for uid, unit in list(session._real_units.items()):
        if unit.get("status") == "destroyed":
            continue
        if uid in participants:
            continue
        if unit.get("status") == "reorganizing":
            continue  # 整编单位由 apply_reorganize_progress 处理
        status = unit.get("status", "ready_for_combat")
        if status == "retreating":
            org_delta, morale_delta = 0.02, 0.02
        elif status == "marching":
            org_delta, morale_delta = 0.04, 0.02
        else:
            org_delta, morale_delta = 0.06, 0.04
        old_org = float(unit.get("organization_level", unit.get("organization", 1.0)))
        old_morale = float(unit.get("morale", 1.0))
        unit["organization_level"] = min(1.0, old_org + org_delta)
        unit["morale"] = min(1.0, old_morale + morale_delta)

    # 组织度>0.1时，combat_incapable 恢复为 ready_for_combat
    for unit in session._real_units.values():
        if (
            unit.get("status") == "combat_incapable"
            and unit.get("organization_level", 0) > 0.1
        ):
            unit["status"] = "ready_for_combat"
