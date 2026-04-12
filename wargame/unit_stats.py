"""
兵种数值与加成规则
实现基础数值读取及 8 类加成函数
"""

import json
import math
from pathlib import Path
from typing import Any, Dict, Literal, Optional

# 配置目录（相对于项目根）
_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

# 单位类型别名映射（与 script.js 统一）
_UNIT_TYPE_ALIAS = {"uav": "drone", "anti_air": "air_defense"}

# 状态名称映射（多种写法统一）
_STATUS_ALIAS = {
    "ready_for_combat": "ready_for_combat",
    "defending": "defending",
    "constructing_fortifications": "constructing_fortifications",
    "marching": "marching",
    "attacking": "attacking",
    "reorganizing": "reorganizing",
    "retreating": "retreating",
    "advance_scouting": "advance_scouting",
    "destroyed": "destroyed",
    "combat_incapable": "combat_incapable",
}

# 软/硬/空中目标类型
_SOFT_TARGETS = {"infantry", "artillery", "special_forces", "air_defense", "electronic_warfare"}
_HARD_TARGETS = {"tank", "mechanized_infantry"}
_AIR_TARGETS = {"drone"}

# 默认参数
_DEFAULT_SUPPLY_THRESHOLD = 200
_DEFAULT_ALPHA_EXP = 0.15
_DEFAULT_ALPHA_MORALE = 0.1
_DEFAULT_ALPHA_ORG = 0.1
_DEFAULT_BETA_FORT = 0.4
_TERRAIN_MARCH_MIN = 0.2
_TERRAIN_MARCH_SCALE = 0.8


def _load_config(name: str) -> Dict[str, Any]:
    """加载 JSON 配置"""
    path = _CONFIG_DIR / f"{name}.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# 懒加载配置
_base_stats: Optional[Dict] = None
_counter_matrix: Optional[Dict] = None
_status_modifier: Optional[Dict] = None
_weather_modifier: Optional[Dict] = None
_daynight_modifier: Optional[Dict] = None


def _get_base_stats() -> Dict:
    global _base_stats
    if _base_stats is None:
        _base_stats = _load_config("unit_type_base_stats")
    return _base_stats


def _get_counter_matrix() -> Dict:
    global _counter_matrix
    if _counter_matrix is None:
        _counter_matrix = _load_config("counter_matrix")
    return _counter_matrix


def _get_status_modifier() -> Dict:
    global _status_modifier
    if _status_modifier is None:
        _status_modifier = _load_config("status_modifier")
    return _status_modifier


def _get_weather_modifier() -> Dict:
    global _weather_modifier
    if _weather_modifier is None:
        _weather_modifier = _load_config("weather_modifier")
    return _weather_modifier


def _get_daynight_modifier() -> Dict:
    global _daynight_modifier
    if _daynight_modifier is None:
        _daynight_modifier = _load_config("daynight_modifier")
    return _daynight_modifier


def _norm_unit_type(unit_type: str) -> str:
    """标准化单位类型（与 script.js 统一）"""
    return _UNIT_TYPE_ALIAS.get(unit_type, unit_type)


def _norm_status(status: str) -> str:
    """标准化状态名"""
    return _STATUS_ALIAS.get(status, status)


def resolve_target_category(unit_type: str) -> Literal["soft", "hard", "air"]:
    """根据单位类型解析目标类别（用于选择攻击/防御维度）"""
    t = _norm_unit_type(unit_type)
    if t in _AIR_TARGETS:
        return "air"
    if t in _HARD_TARGETS:
        return "hard"
    return "soft"


def get_unit_base_stats(unit_type: str) -> Dict[str, Any]:
    """返回兵种基础数值"""
    t = _norm_unit_type(unit_type)
    stats = _get_base_stats()
    if t in stats:
        return stats[t].copy()
    return {}


def _get_attack_or_defense_base(
    unit_type: str,
    target_type: str,
    dimension: Literal["attack", "defense"],
    distance_km: Optional[float] = None,
) -> float:
    """获取攻击或防御基础值（根据目标类型选 soft/hard/anti_air）。
    邻近节点（distance_km <= 1）攻击无人机时使用 soft，因无人机近距可视为地面软目标。
    """
    stats = get_unit_base_stats(unit_type)
    if not stats:
        return 0.0
    cat = resolve_target_category(target_type)
    if cat == "air" and distance_km is not None and distance_km <= 1:
        cat = "soft"
    if dimension == "attack":
        key = "soft_attack" if cat == "soft" else "hard_attack" if cat == "hard" else "anti_air_attack"
    else:
        key = "soft_defense" if cat == "soft" else "hard_defense" if cat == "hard" else "anti_air_defense"
    return float(stats.get(key, 0))


def get_counter_modifier(attacker_type: str, defender_type: str) -> float:
    """兵种克制系数（攻击方对防御方）"""
    a, d = _norm_unit_type(attacker_type), _norm_unit_type(defender_type)
    m = _get_counter_matrix()
    row = m.get(a, m.get(attacker_type, {}))
    return float(row.get(d, row.get(defender_type, 1.0)))


def get_terrain_march_modifier(transportation_level: float) -> float:
    """行军速度地形系数（仅交通等级）"""
    t = max(0, min(1, transportation_level))
    return _TERRAIN_MARCH_MIN + _TERRAIN_MARCH_SCALE * t


def get_exp_morale_org_modifier(
    experience: float,
    morale: float,
    organization: float,
    dimension: Literal["attack", "defense", "march_speed", "recovery"] = "attack",
) -> float:
    """经验、士气、组织度系数"""
    exp = max(0, min(1, experience))
    mor = max(0, min(1, morale))
    org = max(0, min(1, organization))
    return (
        (1 + _DEFAULT_ALPHA_EXP * exp)
        * (1 + _DEFAULT_ALPHA_MORALE * mor)
        * (1 + _DEFAULT_ALPHA_ORG * org)
    )


def get_status_modifier(
    status: str,
    dimension: Literal["attack", "defense", "march_speed", "retreat_speed", "recovery"],
) -> float:
    """状态系数"""
    s = _norm_status(status)
    mod = _get_status_modifier()
    dim_table = mod.get(dimension, {})
    return float(dim_table.get(s, dim_table.get(status, 1.0)))


def get_supply_modifier(
    current_supply: float, supply_threshold: Optional[float] = None
) -> float:
    """补给系数"""
    threshold = supply_threshold or _DEFAULT_SUPPLY_THRESHOLD
    if threshold <= 0:
        return 1.0
    return min(1.0, max(0, current_supply) / threshold)


def get_weather_modifier(
    weather: str,
    dimension: Literal["attack", "defense", "march_speed"] = "attack",
) -> float:
    """天气系数"""
    mod = _get_weather_modifier()
    row = mod.get(weather, mod.get("clear", {}))
    return float(row.get(dimension, 1.0))


def get_daynight_modifier(
    is_night: bool,
    dimension: Literal["attack", "defense", "march_speed"] = "attack",
) -> float:
    """昼夜系数"""
    key = "night" if is_night else "day"
    mod = _get_daynight_modifier()
    row = mod.get(key, mod.get("day", {}))
    return float(row.get(dimension, 1.0))


def get_fort_modifier(fortress_level: float) -> float:
    """堡垒防御系数（仅防御方）"""
    f = max(0, min(1, fortress_level))
    return 1 + _DEFAULT_BETA_FORT * f


def _strength_scale(number: int, unit_type: Optional[str] = None) -> float:
    """兵力规模系数：sqrt(effective_number)/10，上限 2.0。
    effective_number = number * combat_strength_per_unit，体现坦克等重装备单位单件战斗力更高。
    """
    effective_n = max(1, number)
    if unit_type:
        stats = get_unit_base_stats(unit_type)
        strength_per = float(stats.get("combat_strength_per_unit", 1))
        effective_n = max(1, number * strength_per)
    return min(2.0, math.sqrt(effective_n) / 10)


def get_attack_value(
    unit_type: str,
    target_type: str,
    experience: float = 0.5,
    morale: float = 0.5,
    organization: float = 0.5,
    status: str = "ready_for_combat",
    supply: float = 1000,
    weather: str = "clear",
    is_night: bool = False,
    supply_threshold: Optional[float] = None,
    number: Optional[int] = None,
    distance_km: Optional[float] = None,
) -> float:
    """有效攻击值。number 为部队数量时，按兵力规模系数缩放。
    distance_km：攻击方到目标距离，邻近（<=1）攻击无人机时使用 soft_attack。
    """
    base = _get_attack_or_defense_base(unit_type, target_type, "attack", distance_km=distance_km)
    c_counter = get_counter_modifier(unit_type, target_type)
    c_exp = get_exp_morale_org_modifier(experience, morale, organization, "attack")
    c_status = get_status_modifier(status, "attack")
    c_supply = get_supply_modifier(supply, supply_threshold)
    c_weather = get_weather_modifier(weather, "attack")
    c_daynight = get_daynight_modifier(is_night, "attack")
    value = base * c_counter * c_exp * c_status * c_supply * c_weather * c_daynight
    if number is not None:
        value *= _strength_scale(number, unit_type)
    return value


def get_defense_value(
    unit_type: str,
    attacker_type: str,
    experience: float = 0.5,
    morale: float = 0.5,
    organization: float = 0.5,
    status: str = "ready_for_combat",
    supply: float = 1000,
    fortress_level: float = 0,
    weather: str = "clear",
    is_night: bool = False,
    supply_threshold: Optional[float] = None,
    number: Optional[int] = None,
    distance_km: Optional[float] = None,
) -> float:
    """有效防御值。number 为部队数量时，按兵力规模系数缩放。
    distance_km：攻击方到防御方距离，邻近（<=1）时无人机防御使用 soft_defense。
    """
    base = _get_attack_or_defense_base(unit_type, attacker_type, "defense", distance_km=distance_km)
    c_counter = 1.0 / max(0.1, get_counter_modifier(attacker_type, unit_type))
    c_exp = get_exp_morale_org_modifier(experience, morale, organization, "defense")
    c_status = get_status_modifier(status, "defense")
    c_supply = get_supply_modifier(supply, supply_threshold)
    c_fort = get_fort_modifier(fortress_level)
    c_weather = get_weather_modifier(weather, "defense")
    c_daynight = get_daynight_modifier(is_night, "defense")
    value = base * c_counter * c_exp * c_status * c_supply * c_fort * c_weather * c_daynight
    if number is not None:
        value *= _strength_scale(number, unit_type)
    return value


def get_effective_march_speed(
    unit_type: str,
    status: str,
    transportation_level: float = 1.0,
    experience: float = 0.5,
    morale: float = 0.5,
    supply: float = 1000,
    weather: str = "clear",
    supply_threshold: Optional[float] = None,
) -> float:
    """有效行军/进攻/撤退速度（格/回合）"""
    stats = get_unit_base_stats(unit_type)
    if not stats:
        return 0.0
    s = _norm_status(status)
    if s == "retreating":
        base_speed = float(stats.get("retreat_speed", 0))
        use_key = "retreat_speed"
    elif s in ("attacking",):
        base_speed = float(stats.get("attack_advance_speed", 0))
        use_key = "attack_advance_speed"
    else:
        base_speed = float(stats.get("march_speed", 0))
        use_key = "march_speed"
    c_status = get_status_modifier(
        status, "retreat_speed" if use_key == "retreat_speed" else "march_speed"
    )
    if c_status == 0:
        return 0.0
    c_terrain = get_terrain_march_modifier(transportation_level)
    c_exp = get_exp_morale_org_modifier(experience, morale, 0.5, "march_speed")
    c_supply = get_supply_modifier(supply, supply_threshold)
    c_weather = get_weather_modifier(weather, "march_speed")
    return base_speed * c_status * c_terrain * c_exp * c_supply * c_weather
