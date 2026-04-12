"""
第十一节完整 Python API 单元测试
验证损伤、情报、得分、胜负接口
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wargame.api import (
    WargameAPI,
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
    INTEL_UNKNOWN,
)


class TestDamageAPI(unittest.TestCase):
    """损伤计算接口（独立调用）"""

    def test_get_base_damage(self):
        d = get_base_damage("artillery", "infantry", 5.0, 1.0)
        self.assertGreaterEqual(d, 0)
        self.assertLessEqual(d, 1)
        d2 = get_base_damage("artillery", "infantry", 5.0, 0.5)
        self.assertLessEqual(d2, d)

    def test_get_terrain_fort_modifier(self):
        c = get_terrain_fort_modifier("plain", 0)
        self.assertGreater(c, 0)
        c2 = get_terrain_fort_modifier("forest", 0.5)
        self.assertLess(c2, 1)

    def test_get_quality_modifier(self):
        c = get_quality_modifier(0.5, 0.5, 0.5)
        self.assertGreater(c, 0)
        self.assertLessEqual(c, 1)

    def test_get_status_modifier(self):
        c = get_status_modifier("defending")
        self.assertGreater(c, 0)
        c2 = get_status_modifier("retreating")
        self.assertGreater(c2, 1)

    def test_compute_actual_damage(self):
        actual = compute_actual_damage(
            0.5, C_def_env=0.8, C_quality=0.9, C_status=1.0, C_supply_logistics=1.0
        )
        self.assertGreaterEqual(actual, 0)
        self.assertLessEqual(actual, 0.5)

    def test_apply_damage(self):
        unit = {"organization_level": 0.8, "morale": 0.7}
        result = apply_damage(unit, 0.3)
        self.assertIn("organization_level", result)
        self.assertIn("morale", result)
        self.assertIn("suggested_status", result)
        self.assertLess(result["organization_level"], 0.8)

    def test_resolve_engagement(self):
        attackers = [
            {"type": "artillery", "status": "attacking", "experience": 0.5}
        ]
        defenders = [
            {"type": "infantry", "status": "defending", "experience": 0.5, "morale": 0.8}
        ]
        cell = {"terrain": "plain", "fortress_level": 0, "logistics_level": 0.5}
        engagement = resolve_engagement(attackers, defenders, cell, 5.0)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertIn("damage", results[0])
        self.assertIn("new_state", results[0])


class TestSessionAPI(unittest.TestCase):
    """会话级接口（需 WargameSession）"""

    def setUp(self):
        self.grid = [
            [
                {"units": [], "score_point": False, "score_value": 0},
                {
                    "units": [{"party": "red", "status": "ready_for_combat"}],
                    "score_point": True,
                    "score_value": 10,
                },
            ],
            [
                {"units": [], "score_point": False, "score_value": 0},
                {
                    "units": [{"party": "blue", "status": "ready_for_combat"}],
                    "score_point": True,
                    "score_value": 20,
                },
            ],
        ]
        self.sess = create_session_from_battlefield(
            {
                "grid": self.grid,
                "total_turns": 10,
                "attacker_win_score_threshold": 25,
            }
        )
        self.api = WargameAPI(self.sess)

    def test_get_score_points_config(self):
        cfg = self.api.get_score_points_config()
        self.assertIsInstance(cfg, dict)
        self.assertGreater(len(cfg), 0)

    def test_get_current_round(self):
        self.assertEqual(self.api.get_current_round(), 0)

    def test_get_max_rounds(self):
        self.assertEqual(self.api.get_max_rounds(), 10)

    def test_get_attacker_score(self):
        self.assertEqual(self.api.get_attacker_score(), 0)

    def test_is_cell_occupied_by_side(self):
        self.assertTrue(self.api.is_cell_occupied_by_side("0,1", "red"))
        self.assertFalse(self.api.is_cell_occupied_by_side("0,1", "blue"))

    def test_update_score_from_captured_points(self):
        added = self.api.update_score_from_captured_points()
        self.assertEqual(added, 10)
        self.assertEqual(self.api.get_attacker_score(), 10)

    def test_check_victory(self):
        self.assertEqual(self.api.check_victory(), "ongoing")
        self.api._session.attacker_score = 25
        self.assertEqual(self.api.check_victory(), "attacker_win")


class TestIntelAPI(unittest.TestCase):
    """情报接口"""

    def setUp(self):
        self.grid = [
            [
                {"units": [{"party": "red", "status": "ready_for_combat"}], "score_point": False},
                {"units": [], "score_point": False},
            ],
        ]
        self.sess = create_session_from_battlefield(
            {"grid": self.grid, "total_turns": 5, "attacker_win_score_threshold": 10}
        )
        self.api = WargameAPI(self.sess)

    def test_get_visible_units(self):
        visible = self.api.get_visible_units("red")
        self.assertIn("own", visible)
        self.assertIn("enemy", visible)

    def test_get_cell_intel_level(self):
        level = self.api.get_cell_intel_level("red", "0,0")
        self.assertIn(level, [INTEL_UNKNOWN, "approx_area", "estimate", "precise"])


class TestModuleLevelFunctions(unittest.TestCase):
    """模块级便捷函数（session 作为第一参数）"""

    def setUp(self):
        self.grid = [[{"units": [], "score_point": False}]]
        self.sess = create_session_from_battlefield(
            {"grid": self.grid, "total_turns": 5, "attacker_win_score_threshold": 10}
        )

    def test_get_visible_units_with_session(self):
        visible = get_visible_units(self.sess, "red")
        self.assertIn("own", visible)

    def test_get_score_points_config_with_session(self):
        cfg = get_score_points_config(self.sess)
        self.assertIsInstance(cfg, dict)

    def test_check_victory_with_session(self):
        result = check_victory(self.sess)
        self.assertIn(result, ["attacker_win", "defender_win", "ongoing"])


if __name__ == "__main__":
    unittest.main()
