"""
兵种数值与加成规则单元测试
"""

import sys
import unittest
from pathlib import Path

# 确保项目根目录在 path 中
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestCase(unittest.TestCase):
    """兼容 django.test.TestCase 的基类"""
    pass

from wargame.unit_stats import (
    get_unit_base_stats,
    get_attack_value,
    get_defense_value,
    get_counter_modifier,
    get_terrain_march_modifier,
    get_exp_morale_org_modifier,
    get_status_modifier,
    get_supply_modifier,
    get_weather_modifier,
    get_daynight_modifier,
    get_fort_modifier,
    get_effective_march_speed,
    resolve_target_category,
)


class UnitBaseStatsTests(TestCase):
    """兵种基础数值测试"""

    def test_get_unit_base_stats_infantry(self):
        stats = get_unit_base_stats("infantry")
        self.assertIn("soft_attack", stats)
        self.assertIn("march_speed", stats)
        self.assertGreater(stats["soft_attack"], 0)

    def test_get_unit_base_stats_uav_maps_to_drone(self):
        stats_drone = get_unit_base_stats("drone")
        stats_uav = get_unit_base_stats("uav")
        self.assertEqual(stats_drone.get("soft_attack"), stats_uav.get("soft_attack"))

    def test_get_unit_base_stats_anti_air_maps_to_air_defense(self):
        stats = get_unit_base_stats("anti_air")
        stats_ad = get_unit_base_stats("air_defense")
        self.assertEqual(stats.get("anti_air_attack"), stats_ad.get("anti_air_attack"))

    def test_get_unit_base_stats_electronic_warfare(self):
        stats = get_unit_base_stats("electronic_warfare")
        self.assertIn("soft_attack", stats)
        self.assertGreater(stats.get("combat_radius", 0), 0)

    def test_get_unit_base_stats_unknown_returns_empty(self):
        stats = get_unit_base_stats("unknown_type")
        self.assertEqual(stats, {})


class CounterModifierTests(TestCase):
    """兵种克制测试"""

    def test_counter_tank_vs_infantry(self):
        c = get_counter_modifier("tank", "infantry")
        self.assertGreater(c, 1.0)

    def test_counter_air_defense_vs_drone(self):
        c = get_counter_modifier("air_defense", "drone")
        self.assertGreater(c, 1.0)

    def test_counter_drone_vs_air_defense(self):
        c = get_counter_modifier("drone", "air_defense")
        self.assertLess(c, 1.0)

    def test_counter_aliases_work(self):
        c1 = get_counter_modifier("anti_air", "uav")
        c2 = get_counter_modifier("air_defense", "drone")
        self.assertEqual(c1, c2)


class ModifierTests(TestCase):
    """各类加成系数测试"""

    def test_terrain_march_modifier(self):
        self.assertAlmostEqual(get_terrain_march_modifier(1.0), 1.0)
        self.assertLess(get_terrain_march_modifier(0), 1.0)
        self.assertGreater(get_terrain_march_modifier(0.5), 0.2)

    def test_exp_morale_org_modifier(self):
        c = get_exp_morale_org_modifier(1, 1, 1)
        self.assertGreater(c, 1.0)
        c0 = get_exp_morale_org_modifier(0, 0, 0)
        self.assertAlmostEqual(c0, 1.0)

    def test_status_modifier(self):
        c = get_status_modifier("defending", "defense")
        self.assertGreater(c, 1.0)
        c2 = get_status_modifier("retreating", "attack")
        self.assertLess(c2, 1.0)

    def test_supply_modifier(self):
        self.assertAlmostEqual(get_supply_modifier(500, 200), 1.0)
        self.assertLess(get_supply_modifier(50, 200), 1.0)

    def test_weather_modifier(self):
        self.assertAlmostEqual(get_weather_modifier("clear", "attack"), 1.0)
        self.assertLess(get_weather_modifier("fog", "attack"), 1.0)

    def test_daynight_modifier(self):
        self.assertAlmostEqual(get_daynight_modifier(False, "attack"), 1.0)
        self.assertLess(get_daynight_modifier(True, "attack"), 1.0)

    def test_fort_modifier(self):
        self.assertAlmostEqual(get_fort_modifier(0), 1.0)
        self.assertGreater(get_fort_modifier(1.0), 1.0)


class AttackDefenseValueTests(TestCase):
    """有效攻击/防御测试"""

    def test_attack_value_tank_vs_infantry(self):
        av = get_attack_value("tank", "infantry", 0.9, 1, 1, "ready_for_combat", 1000)
        self.assertGreater(av, 0)

    def test_defense_value_infantry_vs_tank(self):
        dv = get_defense_value("infantry", "tank", 0.5, 0.5, 0.5, "defending", 1000, 0.5)
        self.assertGreater(dv, 0)

    def test_defense_with_fortress_increases(self):
        dv0 = get_defense_value("infantry", "tank", 0.5, 0.5, 0.5, "defending", 1000, 0)
        dv1 = get_defense_value("infantry", "tank", 0.5, 0.5, 0.5, "defending", 1000, 1)
        self.assertGreater(dv1, dv0)

    def test_attack_value_scales_with_number(self):
        av_no_num = get_attack_value("tank", "infantry", 0.9, 1, 1, "ready_for_combat", 1000)
        av_small = get_attack_value("tank", "infantry", 0.9, 1, 1, "ready_for_combat", 1000, number=12)
        av_large = get_attack_value("tank", "infantry", 0.9, 1, 1, "ready_for_combat", 1000, number=120)
        self.assertLess(av_small, av_no_num)
        self.assertLess(av_small, av_large)
        self.assertGreater(av_large, av_no_num)

    def test_defense_value_scales_with_number(self):
        dv_no_num = get_defense_value("infantry", "tank", 0.5, 0.5, 0.5, "defending", 1000, 0.5)
        dv_small = get_defense_value("infantry", "tank", 0.5, 0.5, 0.5, "defending", 1000, 0.5, number=12)
        dv_large = get_defense_value("infantry", "tank", 0.5, 0.5, 0.5, "defending", 1000, 0.5, number=120)
        self.assertLess(dv_small, dv_no_num)
        self.assertLess(dv_small, dv_large)
        self.assertGreater(dv_large, dv_no_num)


class EffectiveMarchSpeedTests(TestCase):
    """有效行军速度测试"""

    def test_march_speed_marching_status(self):
        s = get_effective_march_speed("infantry", "marching", 1.0)
        self.assertGreater(s, 0)

    def test_march_speed_retreating_uses_retreat_speed(self):
        s = get_effective_march_speed("infantry", "retreating", 0.8)
        self.assertGreater(s, 0)

    def test_march_speed_ready_zero(self):
        s = get_effective_march_speed("infantry", "ready_for_combat", 1.0)
        self.assertEqual(s, 0)


class ResolveTargetCategoryTests(TestCase):
    """目标类型解析测试"""

    def test_soft_targets(self):
        self.assertEqual(resolve_target_category("infantry"), "soft")
        self.assertEqual(resolve_target_category("artillery"), "soft")

    def test_hard_targets(self):
        self.assertEqual(resolve_target_category("tank"), "hard")
        self.assertEqual(resolve_target_category("mechanized_infantry"), "hard")

    def test_air_targets(self):
        self.assertEqual(resolve_target_category("drone"), "air")
        self.assertEqual(resolve_target_category("uav"), "air")
