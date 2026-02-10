"""
损伤计算模块
对接兵种数值与加成规则，实现损伤公式
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .unit_stats import (
    get_attack_value,
    get_defense_value,
    get_status_modifier as _get_status_modifier_config,
    get_unit_base_stats,
    resolve_target_category,
)

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

# 默认参数
_MAX_DAMAGE_PER_ROUND = 0.4
_SCALE_ORG = 0.3
_SCALE_MORALE = 0.2
_ORG_THRESHOLD_RETREAT = 0.2
_MORALE_THRESHOLD = 0.2
_SCALE_CASUALTY = 0.3  # 损伤转化为人员/装备损失的比例

# 围攻机制
SURROUND_DAMAGE_PER_DIRECTION = 0.08  # 每多一路攻击，损伤增加 8%
SURROUND_MORALE_MULTIPLIER = 1.5  # 被包围时士气损伤倍率

# 工事损伤：敌方攻击造成工事等级下降
FORTRESS_DAMAGE_SCALE = 0.15  # 单回合最大工事损伤系数


def _load_config(name: str) -> Dict[str, Any]:
    path = _CONFIG_DIR / f"{name}.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


_k_matrix: Optional[Dict] = None
_terrain_modifier: Optional[Dict] = None


def _get_k_matrix() -> Dict:
    global _k_matrix
    if _k_matrix is None:
        _k_matrix = _load_config("k_matrix")
    return _k_matrix


def _get_terrain_modifier() -> Dict:
    global _terrain_modifier
    if _terrain_modifier is None:
        _terrain_modifier = _load_config("terrain_modifier")
    return _terrain_modifier


def _norm_unit_type(unit_type: str) -> str:
    alias = {"uav": "drone", "anti_air": "air_defense"}
    return alias.get(unit_type, unit_type)


def f_dist(
    distance_km: float,
    combat_radius: float,
    best_range_min: float = 2.0,
    best_range_max: Optional[float] = None,
) -> float:
    """距离衰减系数。combat_radius=0 表示近战，best_range 由兵种决定"""
    if distance_km <= 0:
        return 1.0
    if combat_radius <= 0:
        return 1.0 if distance_km <= 2 else max(0, 1 - (distance_km - 2) / 5)
    max_r = best_range_max or combat_radius
    if distance_km > max_r:
        return 0.0
    if distance_km < best_range_min:
        return max(0.5, 1 - 0.5 * (best_range_min - distance_km) / best_range_min)
    mid = (best_range_min + max_r) / 2
    if distance_km <= mid:
        return 1.0
    return max(0, 1 - (distance_km - mid) / (max_r - mid))


def get_terrain_def_modifier(terrain_type: str) -> float:
    """地形隐蔽系数（防御方所在格）"""
    t = _get_terrain_modifier()
    return float(t.get(terrain_type, t.get("plain", 1.0)))


def get_terrain_fort_modifier(terrain_type: str, fort_level: float) -> float:
    """地形+堡垒的综合防御系数 C_def_env"""
    c_terrain = get_terrain_def_modifier(terrain_type)
    c_fort = 1 - 0.4 * max(0, min(1, fort_level))
    return c_terrain * c_fort


def get_quality_modifier(
    experience: float,
    morale: float,
    organization: float,
) -> float:
    """防御方素质系数 C_quality（素质高则损伤小，系数 < 1）"""
    exp = max(0, min(1, experience))
    mor = max(0, min(1, morale))
    org = max(0, min(1, organization))
    return (1 - 0.2 * exp) * (1 - 0.15 * mor) * (1 - 0.2 * org)


def get_status_modifier(unit_status: str) -> float:
    """防御方状态系数 C_status（待命/防御减伤，撤退增伤）"""
    mod = _get_status_modifier_config(unit_status, "defense")
    if mod <= 0:
        return 1.0
    return 1.0 / mod


def get_base_damage(
    attacker_type: str,
    defender_type: str,
    distance_km: float = 0,
    *,
    attack_value: Optional[float] = None,
    defense_value: Optional[float] = None,
) -> float:
    """基础损伤。若未提供 attack_value/defense_value，则使用默认单位属性计算"""
    a, d = _norm_unit_type(attacker_type), _norm_unit_type(defender_type)
    stats = get_unit_base_stats(attacker_type)
    combat_radius = float(stats.get("combat_radius", 0))
    if attack_value is None:
        attack_value = get_attack_value(attacker_type, defender_type)
    if defense_value is None:
        defense_value = get_defense_value(defender_type, attacker_type)
    k_matrix = _get_k_matrix()
    k_row = k_matrix.get(a, k_matrix.get(attacker_type, {}))
    k = float(k_row.get(d, k_row.get(defender_type, 0.5)))
    dist_factor = f_dist(distance_km, combat_radius)
    if defense_value <= 0:
        raw = attack_value * k * dist_factor / 50
    else:
        ratio = attack_value / (attack_value + defense_value + 1)
        raw = ratio * k * dist_factor
    return min(1.0, max(0, raw))


def compute_actual_damage(
    base_damage: float,
    C_def_env: float = 1.0,
    C_quality: float = 1.0,
    C_status: float = 1.0,
    C_supply_logistics: float = 1.0,
    max_damage: Optional[float] = None,
) -> float:
    """实际损伤 = base_damage * 各修正系数，并 clamp"""
    d = base_damage * C_def_env * C_quality * C_status * C_supply_logistics
    cap = max_damage if max_damage is not None else _MAX_DAMAGE_PER_ROUND
    return min(cap, max(0, d))


def apply_damage(
    unit: Dict[str, Any],
    actual_damage: float,
    scale_org: Optional[float] = None,
    scale_morale: Optional[float] = None,
    org_threshold: Optional[float] = None,
    morale_threshold: Optional[float] = None,
    number: Optional[int] = None,
    scale_casualty: Optional[float] = None,
) -> Dict[str, Any]:
    """应用损伤到单位，更新组织度、士气，返回建议新状态及 casualty"""
    scale_org = scale_org or _SCALE_ORG
    scale_morale = scale_morale or _SCALE_MORALE
    org_th = org_threshold or _ORG_THRESHOLD_RETREAT
    mor_th = morale_threshold or _MORALE_THRESHOLD
    org = float(unit.get("organization_level", unit.get("organization", 1)))
    mor = float(unit.get("morale", 1))
    org_new = max(0, org - actual_damage * scale_org)
    mor_new = max(0, mor - actual_damage * scale_morale)
    result = {"organization_level": org_new, "morale": mor_new}
    if org_new <= 0:
        result["suggested_status"] = "destroyed"
    elif org_new <= org_th or mor_new <= mor_th:
        result["suggested_status"] = "retreating"
    else:
        result["suggested_status"] = unit.get("status", "ready_for_combat")
    # casualty：损伤转化为人员/装备损失
    if number is not None:
        sc = scale_casualty if scale_casualty is not None else _SCALE_CASUALTY
        result["casualty"] = round(actual_damage * number * sc)
    else:
        result["casualty"] = 0
    return result


def resolve_engagement(
    attackers: List[Dict[str, Any]],
    defenders: List[Dict[str, Any]],
    cell: Dict[str, Any],
    distance_km: float = 0,
    *,
    attack_directions_count: int = 1,
    is_surrounded: bool = False,
) -> Dict[str, Any]:
    """
    计算一次打击，返回各防御方与攻击方受到的损伤及状态变化。

    罗列所有 (attacker_i, defender_j) 对，攻击方攻击力按防守部队总数 n 均摊，
    每支攻击部队分别算输出，防守方直接承受来自各攻击方的伤害加和。
    同时计算防御方反击对攻击方造成的损伤。

    attack_directions_count: 攻击路数，多路围攻时增加损伤
    is_surrounded: 是否被包围，被包围时增加士气损伤

    Returns:
        {"defender_results": [...], "attacker_results": [...]}
    """
    terrain = cell.get("terrain", "plain")
    fortress_level = float(cell.get("fortress_level", 0))
    logistics_level = float(cell.get("logistics_level", 0.5))
    weather = cell.get("weather", "clear")
    is_night = cell.get("is_night", False)
    C_terrain = get_terrain_def_modifier(terrain)
    C_def_env = C_terrain * (1 - 0.4 * fortress_level)

    def _defender_id(u: Dict) -> str:
        return u.get("_uid") or u.get("id") or u.get("name") or str(id(u))

    valid_attackers = [
        a for a in attackers
        if a.get("status") == "attacking"
    ]
    valid_defenders = [d for d in defenders if d.get("status") != "destroyed"]
    n_defenders = max(1, len(valid_defenders))

    results = []

    for def_unit in defenders:
        defender_id = _defender_id(def_unit)
        def_number = def_unit.get("number", 100)
        if def_unit.get("status") == "destroyed":
            results.append({
                "unit": def_unit,
                "defender_id": defender_id,
                "damage": 0,
                "new_state": def_unit.get("status"),
                "organization_level": float(def_unit.get("organization_level", def_unit.get("organization", 0))),
                "morale": float(def_unit.get("morale", 0)),
                "organization_damage": 0,
                "morale_damage": 0,
                "casualty": 0,
            })
            continue

        total_damage = 0.0
        for atk_unit in valid_attackers:
            atk_number = atk_unit.get("number", 100)
            av_full = get_attack_value(
                atk_unit.get("type", "infantry"),
                def_unit.get("type", "infantry"),
                experience=float(atk_unit.get("experience", 0.5)),
                morale=float(atk_unit.get("morale", 0.5)),
                organization=float(atk_unit.get("organization_level", atk_unit.get("organization", 0.5))),
                status=atk_unit.get("status", "ready_for_combat"),
                supply=float(atk_unit.get("supplies", atk_unit.get("supply", 1000))),
                weather=weather,
                is_night=is_night,
                number=atk_number,
                distance_km=distance_km,
            )
            av_ij = av_full / n_defenders
            dv_j = get_defense_value(
                def_unit.get("type", "infantry"),
                atk_unit.get("type", "infantry"),
                experience=float(def_unit.get("experience", 0.5)),
                morale=float(def_unit.get("morale", 0.5)),
                organization=float(def_unit.get("organization_level", def_unit.get("organization", 0.5))),
                status=def_unit.get("status", "ready_for_combat"),
                supply=float(def_unit.get("supplies", def_unit.get("supply", 1000))),
                fortress_level=fortress_level,
                weather=weather,
                is_night=is_night,
                number=def_number,
                distance_km=distance_km,
            )
            base_ij = get_base_damage(
                atk_unit.get("type", "infantry"),
                def_unit.get("type", "infantry"),
                distance_km,
                attack_value=av_ij,
                defense_value=dv_j,
            )
            C_quality = (1 - 0.2 * float(def_unit.get("experience", 0))) * (
                1 - 0.15 * float(def_unit.get("morale", 0))
            ) * (1 - 0.2 * float(def_unit.get("organization_level", def_unit.get("organization", 0))))
            C_status = get_status_modifier(def_unit.get("status", "ready_for_combat"))
            C_supply = min(1, logistics_level + 0.5)
            actual_ij = compute_actual_damage(base_ij, C_def_env, C_quality, C_status, C_supply)
            actual_ij *= 1 + max(0, attack_directions_count - 1) * SURROUND_DAMAGE_PER_DIRECTION
            actual_ij = min(_MAX_DAMAGE_PER_ROUND, max(0, actual_ij))
            total_damage += actual_ij

        scale_morale = (
            _SCALE_MORALE * SURROUND_MORALE_MULTIPLIER if is_surrounded else _SCALE_MORALE
        )
        old_org = float(def_unit.get("organization_level", def_unit.get("organization", 1)))
        old_morale = float(def_unit.get("morale", 1))
        applied = apply_damage(
            def_unit, total_damage, scale_morale=scale_morale, number=def_number
        )
        results.append({
            "unit": def_unit,
            "defender_id": defender_id,
            "damage": total_damage,
            "new_state": applied["suggested_status"],
            "organization_level": applied["organization_level"],
            "morale": applied["morale"],
            "organization_damage": old_org - applied["organization_level"],
            "morale_damage": old_morale - applied["morale"],
            "casualty": applied["casualty"],
        })

    agg_attack = 0.0
    agg_defense = 0.0
    def_ref = valid_defenders[0] if valid_defenders else None
    atk_ref = valid_attackers[0] if valid_attackers else None
    if def_ref and atk_ref:
        for atk_unit in valid_attackers:
            agg_attack += get_attack_value(
                atk_unit.get("type", "infantry"),
                def_ref.get("type", "infantry"),
                experience=float(atk_unit.get("experience", 0.5)),
                morale=float(atk_unit.get("morale", 0.5)),
                organization=float(atk_unit.get("organization_level", atk_unit.get("organization", 0.5))),
                status=atk_unit.get("status", "ready_for_combat"),
                supply=float(atk_unit.get("supplies", atk_unit.get("supply", 1000))),
                weather=weather,
                is_night=is_night,
                number=atk_unit.get("number", 100),
                distance_km=distance_km,
            )
        for def_unit in valid_defenders:
            agg_defense += get_defense_value(
                def_unit.get("type", "infantry"),
                atk_ref.get("type", "infantry"),
                experience=float(def_unit.get("experience", 0.5)),
                morale=float(def_unit.get("morale", 0.5)),
                organization=float(def_unit.get("organization_level", def_unit.get("organization", 0.5))),
                status=def_unit.get("status", "ready_for_combat"),
                supply=float(def_unit.get("supplies", def_unit.get("supply", 1000))),
                fortress_level=fortress_level,
                weather=weather,
                is_night=is_night,
                number=def_unit.get("number", 100),
                distance_km=distance_km,
            )

    fortress_damage = 0.0
    if agg_attack > 0 and results:
        ratio = agg_attack / (agg_attack + agg_defense + 1)
        fortress_damage = FORTRESS_DAMAGE_SCALE * ratio
        results[0]["fortress_damage"] = fortress_damage

    # 防御方反击
    C_attacker_env = C_terrain
    n_attackers = max(1, len(valid_attackers))
    attacker_results = []

    def _attacker_id(u: Dict) -> str:
        return u.get("_uid") or u.get("id") or u.get("name") or str(id(u))

    for atk_unit in valid_attackers:
        atk_id = _attacker_id(atk_unit)
        atk_number = atk_unit.get("number", 100)

        total_damage = 0.0
        for def_unit in valid_defenders:
            def_number = def_unit.get("number", 100)
            # 防御方作为反击的“攻击方”
            av_full = get_attack_value(
                def_unit.get("type", "infantry"),
                atk_unit.get("type", "infantry"),
                experience=float(def_unit.get("experience", 0.5)),
                morale=float(def_unit.get("morale", 0.5)),
                organization=float(def_unit.get("organization_level", def_unit.get("organization", 0.5))),
                status=def_unit.get("status", "ready_for_combat"),
                supply=float(def_unit.get("supplies", def_unit.get("supply", 1000))),
                weather=weather,
                is_night=is_night,
                number=def_number,
                distance_km=distance_km,
            )
            av_ij = av_full / n_attackers
            dv_j = get_defense_value(
                atk_unit.get("type", "infantry"),
                def_unit.get("type", "infantry"),
                experience=float(atk_unit.get("experience", 0.5)),
                morale=float(atk_unit.get("morale", 0.5)),
                organization=float(atk_unit.get("organization_level", atk_unit.get("organization", 0.5))),
                status=atk_unit.get("status", "ready_for_combat"),
                supply=float(atk_unit.get("supplies", atk_unit.get("supply", 1000))),
                fortress_level=0,
                weather=weather,
                is_night=is_night,
                number=atk_number,
                distance_km=distance_km,
            )
            base_ij = get_base_damage(
                def_unit.get("type", "infantry"),
                atk_unit.get("type", "infantry"),
                distance_km,
                attack_value=av_ij,
                defense_value=dv_j,
            )
            C_quality = (1 - 0.2 * float(atk_unit.get("experience", 0))) * (
                1 - 0.15 * float(atk_unit.get("morale", 0))
            ) * (1 - 0.2 * float(atk_unit.get("organization_level", atk_unit.get("organization", 0))))
            C_status = get_status_modifier(atk_unit.get("status", "ready_for_combat"))
            C_supply = min(1, logistics_level + 0.5)
            actual_ij = compute_actual_damage(base_ij, C_attacker_env, C_quality, C_status, C_supply)
            actual_ij = min(_MAX_DAMAGE_PER_ROUND, max(0, actual_ij))
            total_damage += actual_ij

        old_org = float(atk_unit.get("organization_level", atk_unit.get("organization", 1)))
        old_morale = float(atk_unit.get("morale", 1))
        applied = apply_damage(atk_unit, total_damage, number=atk_number)
        attacker_results.append({
            "unit": atk_unit,
            "attacker_id": atk_id,
            "damage": total_damage,
            "organization_damage": old_org - applied["organization_level"],
            "morale_damage": old_morale - applied["morale"],
            "casualty": applied["casualty"],
        })

    return {"defender_results": results, "attacker_results": attacker_results}
