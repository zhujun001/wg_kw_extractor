"""
损伤计算模块单元测试
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestCase(unittest.TestCase):
    """兼容 django.test.TestCase 的基类"""
    pass

from wargame.damage import (
    get_base_damage,
    compute_actual_damage,
    apply_damage,
    resolve_engagement,
    get_terrain_def_modifier,
    f_dist,
)


class BaseDamageTests(TestCase):
    """基础损伤测试"""

    def test_base_damage_positive(self):
        d = get_base_damage("tank", "infantry", 0)
        self.assertGreaterEqual(d, 0)
        self.assertLessEqual(d, 1)

    def test_base_damage_tank_vs_infantry_greater_than_infantry_vs_tank(self):
        d1 = get_base_damage("tank", "infantry", 1)
        d2 = get_base_damage("infantry", "tank", 1)
        self.assertGreater(d1, d2)

    def test_base_damage_air_defense_vs_drone(self):
        d = get_base_damage("air_defense", "drone", 2)
        self.assertGreater(d, 0)

    def test_base_damage_aliases_work(self):
        d = get_base_damage("anti_air", "uav", 2)
        self.assertGreater(d, 0)


class ComputeActualDamageTests(TestCase):
    """实际损伤计算测试"""

    def test_compute_actual_damage_clamp(self):
        d = compute_actual_damage(2.0, 1, 1, 1, 1, max_damage=0.4)
        self.assertLessEqual(d, 0.4)
        self.assertGreaterEqual(d, 0)

    def test_compute_actual_damage_modifiers_reduce(self):
        d_full = compute_actual_damage(0.3, 1, 1, 1, 1)
        d_reduced = compute_actual_damage(0.3, 0.6, 0.8, 0.9, 0.9)
        self.assertLess(d_reduced, d_full)


class ApplyDamageTests(TestCase):
    """损伤应用测试"""

    def test_apply_damage_reduces_org_morale(self):
        unit = {"organization_level": 1, "morale": 1, "status": "ready_for_combat"}
        result = apply_damage(unit, 0.3)
        self.assertLess(result["organization_level"], 1)
        self.assertLess(result["morale"], 1)

    def test_apply_damage_returns_casualty_when_number_provided(self):
        unit = {"organization_level": 1, "morale": 1, "status": "ready_for_combat"}
        result = apply_damage(unit, 0.4, number=100)
        self.assertIn("casualty", result)
        self.assertGreater(result["casualty"], 0)
        # casualty ≈ 0.4 * 100 * 0.3 = 12
        self.assertGreaterEqual(result["casualty"], 10)
        self.assertLessEqual(result["casualty"], 15)

    def test_apply_damage_zero_casualty_when_no_number(self):
        unit = {"organization_level": 1, "morale": 1, "status": "ready_for_combat"}
        result = apply_damage(unit, 0.4)
        self.assertEqual(result["casualty"], 0)

class ResolveEngagementTests(TestCase):
    """交战结算测试"""

    def test_resolve_engagement_returns_results(self):
        attackers = [
            {
                "type": "tank",
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "ready_for_combat",
            }
        ]
        defenders = [
            {
                "type": "infantry",
                "experience": 0.6,
                "morale": 0.8,
                "organization_level": 0.9,
                "supplies": 200,
                "status": "defending",
            }
        ]
        cell = {
            "terrain": "plain",
            "fortress_level": 0,
            "logistics_level": 0.5,
        }
        engagement = resolve_engagement(attackers, defenders, cell, 1)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertIn("damage", results[0])
        self.assertIn("new_state", results[0])

    def test_resolve_engagement_returns_defender_id_and_casualty(self):
        attackers = [
            {
                "name": "tank1",
                "type": "tank",
                "number": 12,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "ready_for_combat",
            }
        ]
        defenders = [
            {
                "name": "inf1",
                "type": "infantry",
                "number": 80,
                "experience": 0.6,
                "morale": 0.8,
                "organization_level": 0.9,
                "supplies": 200,
                "status": "defending",
            }
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        engagement = resolve_engagement(attackers, defenders, cell, 1)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertIn("defender_id", r)
        self.assertIn("organization_damage", r)
        self.assertIn("morale_damage", r)
        self.assertIn("casualty", r)
        if r["damage"] > 0:
            self.assertGreaterEqual(r["casualty"], 0)

    def test_number_affects_damage_larger_attacker_deals_more(self):
        small_attacker = [
            {
                "type": "tank",
                "number": 4,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "attacking",
            }
        ]
        large_attacker = [
            {
                "type": "tank",
                "number": 120,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "attacking",
            }
        ]
        defenders = [
            {
                "type": "infantry",
                "number": 80,
                "experience": 0.6,
                "morale": 0.8,
                "organization_level": 0.9,
                "supplies": 200,
                "status": "defending",
            }
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        r_small = resolve_engagement(small_attacker, defenders, cell, 1)["defender_results"][0]
        r_large = resolve_engagement(large_attacker, defenders, cell, 1)["defender_results"][0]
        self.assertGreater(r_large["damage"], r_small["damage"])
        self.assertGreater(r_large["casualty"], r_small["casualty"])

    def test_resolve_engagement_skips_destroyed_defenders(self):
        attackers = [{"type": "tank", "experience": 0.5, "morale": 0.5, "organization_level": 0.5,
                     "supplies": 500, "status": "attacking"}]
        defenders = [
            {"type": "infantry", "status": "destroyed"},
            {"type": "infantry", "status": "ready_for_combat", "experience": 0.5, "morale": 0.5,
             "organization_level": 0.5, "supplies": 500},
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        engagement = resolve_engagement(attackers, defenders, cell)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 2)
        self.assertTrue(any(r["damage"] > 0 for r in results))

    def test_fortress_damage_from_attack(self):
        """强攻击方 vs 弱防御方：工事损伤 > 0"""
        strong_attacker = [
            {
                "type": "tank",
                "number": 24,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "attacking",
            }
        ]
        weak_defender = [
            {
                "type": "infantry",
                "number": 50,
                "experience": 0.3,
                "morale": 0.5,
                "organization_level": 0.5,
                "supplies": 100,
                "status": "ready_for_combat",
            }
        ]
        cell = {"terrain": "plain", "fortress_level": 0.5, "logistics_level": 0.5}
        engagement = resolve_engagement(strong_attacker, weak_defender, cell, 1)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertIn("fortress_damage", results[0])
        self.assertGreater(results[0]["fortress_damage"], 0)

    def test_fortress_damage_weak_attacker_smaller(self):
        """弱攻击方 vs 强防御方：工事损伤较小"""
        weak_attacker = [
            {
                "type": "infantry",
                "number": 30,
                "experience": 0.3,
                "morale": 0.5,
                "organization_level": 0.5,
                "supplies": 100,
                "status": "attacking",
            }
        ]
        strong_defender = [
            {
                "type": "tank",
                "number": 12,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "defending",
            }
        ]
        cell = {"terrain": "plain", "fortress_level": 0.3, "logistics_level": 0.5}
        engagement = resolve_engagement(weak_attacker, strong_defender, cell, 1)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertIn("fortress_damage", results[0])
        fortress_dmg_weak = results[0]["fortress_damage"]
        # 强攻击方 vs 弱防御方
        strong_attacker = [
            {
                "type": "tank",
                "number": 24,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "attacking",
            }
        ]
        weak_defender = [
            {
                "type": "infantry",
                "number": 50,
                "experience": 0.3,
                "morale": 0.5,
                "organization_level": 0.5,
                "supplies": 100,
                "status": "ready_for_combat",
            }
        ]
        engagement_strong = resolve_engagement(strong_attacker, weak_defender, cell, 1)
        fortress_dmg_strong = engagement_strong["defender_results"][0]["fortress_damage"]
        self.assertLess(fortress_dmg_weak, fortress_dmg_strong)

    def test_resolve_engagement_multi_defenders_av_divided_by_n(self):
        """多防守方时攻击力按 n 均摊，总伤害不放大"""
        attackers = [
            {
                "type": "tank",
                "number": 12,
                "experience": 0.9,
                "morale": 1,
                "organization_level": 1,
                "supplies": 600,
                "status": "attacking",
            }
        ]
        one_defender = [
            {
                "type": "infantry",
                "number": 80,
                "experience": 0.6,
                "morale": 0.8,
                "organization_level": 0.9,
                "supplies": 200,
                "status": "defending",
            }
        ]
        three_defenders = [
            {"type": "infantry", "number": 80, "experience": 0.6, "morale": 0.8,
             "organization_level": 0.9, "supplies": 200, "status": "defending"},
            {"type": "infantry", "number": 80, "experience": 0.6, "morale": 0.8,
             "organization_level": 0.9, "supplies": 200, "status": "defending"},
            {"type": "infantry", "number": 80, "experience": 0.6, "morale": 0.8,
             "organization_level": 0.9, "supplies": 200, "status": "defending"},
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        r1 = resolve_engagement(attackers, one_defender, cell, 1)["defender_results"][0]
        r3_list = resolve_engagement(attackers, three_defenders, cell, 1)["defender_results"]
        total_damage_3 = sum(r["damage"] for r in r3_list)
        self.assertGreater(r1["damage"], 0)
        self.assertEqual(len(r3_list), 3)
        self.assertTrue(all(r["damage"] > 0 for r in r3_list))
        self.assertLess(total_damage_3, r1["damage"] * 3)

    def test_resolve_engagement_multi_attackers_per_pair(self):
        """多攻击方时每支攻击部队分别算输出，使用各自兵种类型"""
        tank_attacker = [
            {"type": "tank", "number": 12, "experience": 0.9, "morale": 1,
             "organization_level": 1, "supplies": 600, "status": "attacking"},
        ]
        mixed_attackers = [
            {"type": "tank", "number": 12, "experience": 0.9, "morale": 1,
             "organization_level": 1, "supplies": 600, "status": "attacking"},
            {"type": "artillery", "number": 8, "experience": 0.8, "morale": 0.9,
             "organization_level": 0.9, "supplies": 500, "status": "attacking"},
        ]
        defenders = [
            {"type": "infantry", "number": 80, "experience": 0.6, "morale": 0.8,
             "organization_level": 0.9, "supplies": 200, "status": "defending"},
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        r_tank = resolve_engagement(tank_attacker, defenders, cell, 1)["defender_results"][0]
        r_mixed = resolve_engagement(mixed_attackers, defenders, cell, 1)["defender_results"][0]
        self.assertGreater(r_mixed["damage"], r_tank["damage"])

    def test_fortress_damage_with_zero_fortress_level(self):
        """fortress_level=0 时仍按公式计算工事损伤"""
        attackers = [
            {
                "type": "tank",
                "number": 12,
                "experience": 0.8,
                "morale": 0.9,
                "organization_level": 0.9,
                "supplies": 500,
                "status": "attacking",
            }
        ]
        defenders = [
            {
                "type": "infantry",
                "number": 80,
                "experience": 0.5,
                "morale": 0.7,
                "organization_level": 0.7,
                "supplies": 300,
                "status": "defending",
            }
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        engagement = resolve_engagement(attackers, defenders, cell, 1)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertIn("fortress_damage", results[0])
        self.assertGreater(results[0]["fortress_damage"], 0)

    def test_attackers_take_counterattack_damage(self):
        """防御方反击：攻击方应受到损伤"""
        attackers = [
            {
                "name": "atk1",
                "type": "infantry",
                "number": 300,
                "experience": 0.5,
                "morale": 0.7,
                "organization_level": 0.8,
                "supplies": 500,
                "status": "attacking",
            }
        ]
        defenders = [
            {
                "name": "def1",
                "type": "infantry",
                "number": 235,
                "experience": 0.6,
                "morale": 0.8,
                "organization_level": 0.8,
                "supplies": 400,
                "status": "defending",
            }
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        engagement = resolve_engagement(attackers, defenders, cell, 1)
        atk_results = engagement["attacker_results"]
        self.assertEqual(len(atk_results), 1)
        self.assertGreater(atk_results[0]["damage"], 0)
        self.assertGreater(atk_results[0]["casualty"], 0)


class TerrainModifierTests(TestCase):
    """地形修正测试"""

    def test_plain_full_damage(self):
        self.assertAlmostEqual(get_terrain_def_modifier("plain"), 1.0)

    def test_forest_reduces_damage(self):
        self.assertLess(get_terrain_def_modifier("forest"), 1.0)


class FDistTests(TestCase):
    """距离衰减测试"""

    def test_zero_distance_full_factor(self):
        self.assertEqual(f_dist(0, 10), 1.0)
        self.assertEqual(f_dist(0, 0), 1.0)

    def test_beyond_range_zero(self):
        self.assertEqual(f_dist(100, 10), 0.0)
