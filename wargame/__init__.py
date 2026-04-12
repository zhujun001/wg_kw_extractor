"""
兵棋推演规则引擎
包含损伤计算、兵种数值、加成规则等
第十一节完整 API 见 wargame.api
"""

from .api import (
    WargameAPI,
    WargameSession,
    apply_damage,
    check_victory,
    compute_actual_damage,
    create_session_from_battlefield,
    get_attacker_score,
    get_base_damage,
    get_cell_intel_level,
    get_current_round,
    get_max_rounds,
    get_quality_modifier,
    get_score_points_config,
    get_status_modifier,
    get_terrain_fort_modifier,
    get_unit_estimate,
    get_visible_units,
    is_cell_occupied_by_side,
    resolve_engagement,
    update_intel,
    update_score_from_captured_points,
)
from .damage import (
    f_dist,
    get_terrain_def_modifier,
)
from .intel import (
    IntelView,
    INTEL_APPROX_AREA,
    INTEL_ESTIMATE,
    INTEL_PRECISE,
    INTEL_SPECULATION,
    INTEL_UNKNOWN,
)
from .unit_stats import (
    get_attack_value,
    get_counter_modifier,
    get_defense_value,
    get_effective_march_speed,
    get_exp_morale_org_modifier,
    get_fort_modifier,
    get_supply_modifier,
    get_terrain_march_modifier,
    get_unit_base_stats,
    get_weather_modifier,
    get_daynight_modifier,
    resolve_target_category,
)

__all__ = [
    # 损伤计算
    "get_base_damage",
    "compute_actual_damage",
    "apply_damage",
    "resolve_engagement",
    "get_terrain_def_modifier",
    "get_terrain_fort_modifier",
    "get_quality_modifier",
    "get_status_modifier",
    "f_dist",
    # 情报
    "get_visible_units",
    "get_unit_estimate",
    "get_cell_intel_level",
    "update_intel",
    "IntelView",
    "INTEL_UNKNOWN",
    "INTEL_SPECULATION",
    "INTEL_APPROX_AREA",
    "INTEL_ESTIMATE",
    "INTEL_PRECISE",
    # 会话与得分
    "WargameSession",
    "WargameAPI",
    "create_session_from_battlefield",
    "get_score_points_config",
    "get_current_round",
    "get_max_rounds",
    "get_attacker_score",
    "is_cell_occupied_by_side",
    "update_score_from_captured_points",
    "check_victory",
    # 兵种数值
    "get_unit_base_stats",
    "get_attack_value",
    "get_defense_value",
    "get_counter_modifier",
    "get_terrain_march_modifier",
    "get_exp_morale_org_modifier",
    "get_supply_modifier",
    "get_weather_modifier",
    "get_daynight_modifier",
    "get_fort_modifier",
    "get_effective_march_speed",
    "resolve_target_category",
]
