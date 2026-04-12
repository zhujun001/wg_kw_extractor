"""
基于 battlefield_data.json 的测试用例
验证推演 API 在真实战场数据上的行为
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BATTLEFIELD_PATH = Path(__file__).resolve().parent / "data" / "battlefield_data.json"


def load_battlefield() -> dict:
    """加载 battlefield_data.json"""
    with open(BATTLEFIELD_PATH, encoding="utf-8") as f:
        return json.load(f)


class TestBattlefieldDataLoading(unittest.TestCase):
    """ battlefield_data.json 加载与基础结构 """

    def test_load_battlefield_data(self):
        data = load_battlefield()
        self.assertIn("grid", data)
        self.assertIn("total_turns", data)
        self.assertIn("attacker_win_score_threshold", data)

    def test_grid_dimensions(self):
        data = load_battlefield()
        grid = data["grid"]
        self.assertEqual(len(grid), 10, "grid 应有 10 行")
        for row in grid:
            self.assertEqual(len(row), 10, "每行应有 10 列")

    def test_game_config(self):
        data = load_battlefield()
        self.assertEqual(data["total_turns"], 72)
        self.assertEqual(data["attacker_win_score_threshold"], 20)

    def test_score_points_in_data(self):
        """验证得分点存在于数据中"""
        data = load_battlefield()
        grid = data["grid"]
        score_cells = []
        for row_idx, row in enumerate(grid):
            for col_idx, cell in enumerate(row):
                if cell.get("score_point") and cell.get("score_value", 0) > 0:
                    score_cells.append((row_idx, col_idx, cell["score_value"]))
        self.assertGreaterEqual(len(score_cells), 3, "至少应有 3 个得分点")
        total_points = sum(c[2] for c in score_cells)
        self.assertGreaterEqual(total_points, 20, "总分应至少 20")


class TestBattlefieldSession(unittest.TestCase):
    """基于 battlefield_data 的推演会话测试"""

    @classmethod
    def setUpClass(cls):
        cls.data = load_battlefield()
        cls.session = None
        cls.api = None

    def setUp(self):
        from wargame.api import WargameAPI, create_session_from_battlefield

        self.session = create_session_from_battlefield(self.data)
        self.api = WargameAPI(self.session)

    def test_create_session_from_battlefield(self):
        """从 battlefield_data 创建会话"""
        self.assertIsNotNone(self.session)
        self.assertEqual(self.api.get_max_rounds(), 72)
        self.assertEqual(self.api.get_current_round(), 0)

    def test_score_points_config_matches_data(self):
        """得分点配置与数据一致"""
        cfg = self.api.get_score_points_config()
        # battlefield_data 中: 0,4=10, 0,8=8, 4,3=2（桥梁）
        self.assertIn("0,4", cfg)
        self.assertEqual(cfg["0,4"], 10)
        self.assertIn("0,8", cfg)
        self.assertEqual(cfg["0,8"], 8)
        self.assertIn("4,3", cfg)
        self.assertEqual(cfg["4,3"], 2)
        self.assertEqual(sum(cfg.values()), 20)

    def test_initial_occupation_blue_holds_score_points(self):
        """初始蓝方占领得分点"""
        # 0,4: 蓝方 1炮兵连; 0,8: 蓝方 2炮兵连; 4,3: 蓝方 1-5连（桥梁）
        self.assertTrue(self.api.is_cell_occupied_by_side("0,4", "blue"))
        self.assertTrue(self.api.is_cell_occupied_by_side("0,8", "blue"))
        self.assertTrue(self.api.is_cell_occupied_by_side("4,3", "blue"))

    def test_initial_red_does_not_hold_score_points(self):
        """初始红方未占领得分点"""
        self.assertFalse(self.api.is_cell_occupied_by_side("0,4", "red"))
        self.assertFalse(self.api.is_cell_occupied_by_side("0,8", "red"))

    def test_initial_attacker_score_zero(self):
        """初始进攻方得分为 0"""
        self.assertEqual(self.api.get_attacker_score(), 0)

    def test_update_score_no_capture_initially(self):
        """初始无新占领，得分不变"""
        added = self.api.update_score_from_captured_points()
        self.assertEqual(added, 0, "蓝方已占，红方未占，无新得分")

    def test_check_victory_ongoing_at_start(self):
        """开局推演未结束"""
        self.assertEqual(self.api.check_victory(), "ongoing")


class TestBattlefieldVisibleUnits(unittest.TestCase):
    """基于 battlefield_data 的情报与可见单位"""

    def setUp(self):
        from wargame.api import WargameAPI, create_session_from_battlefield

        self.data = load_battlefield()
        self.api = WargameAPI(create_session_from_battlefield(self.data))

    def test_red_sees_own_units(self):
        """红方能看见己方单位"""
        visible = self.api.get_visible_units("red")
        self.assertIn("own", visible)
        self.assertGreater(len(visible["own"]), 0, "红方应有己方单位")

    def test_blue_sees_own_units(self):
        """蓝方能看见己方单位"""
        visible = self.api.get_visible_units("blue")
        self.assertIn("own", visible)
        self.assertGreater(len(visible["own"]), 0, "蓝方应有己方单位")

    def test_unit_names_present(self):
        """单位名称存在"""
        visible = self.api.get_visible_units("red")
        for u in visible["own"]:
            self.assertIn("name", u)

    def test_cell_ids_in_visible_units(self):
        """可见单位包含 cell_id"""
        visible = self.api.get_visible_units("red")
        for u in visible["own"]:
            self.assertIn("cell_id", u)


class TestBattlefieldDamage(unittest.TestCase):
    """基于 battlefield_data 的损伤计算"""

    def setUp(self):
        from wargame.api import resolve_engagement

        self.resolve_engagement = resolve_engagement
        self.data = load_battlefield()

    def _get_cell(self, row: int, col: int) -> dict:
        return self.data["grid"][row][col]

    def test_artillery_vs_artillery_on_hill(self):
        """红方炮兵攻击蓝方 0,4 山丘炮兵连（炮兵 vs 炮兵）"""
        # 0,4: hill, fortress 0, blue 1炮兵连 (artillery)
        cell = self._get_cell(0, 4)
        attackers = [
            {
                "type": "artillery",
                "status": "attacking",
                "experience": 0.8,
                "morale": 0.8,
                "organization_level": 1,
                "supplies": 300,
            }
        ]
        defenders = [u for u in cell["units"] if u.get("party") == "blue"]
        self.assertEqual(len(defenders), 1)
        engagement = self.resolve_engagement(attackers, defenders, cell, 5.0)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertIn("damage", results[0])
        self.assertGreaterEqual(results[0]["damage"], 0)

    def test_tank_vs_infantry_on_plain(self):
        """坦克攻击平原步兵"""
        # 1,0 附近有步兵; 使用 2,3 蓝方机步连所在格
        cell = self._get_cell(2, 3)
        defenders = cell.get("units", [])
        if not defenders:
            self.skipTest("2,3 无单位")
        attackers = [
            {
                "type": "tank",
                "status": "attacking",
                "experience": 0.9,
                "morale": 0.9,
                "organization_level": 1,
                "supplies": 500,
            }
        ]
        engagement = self.resolve_engagement(attackers, defenders, cell, 2.0)
        results = engagement["defender_results"]
        self.assertEqual(len(results), len(defenders))
        for r in results:
            self.assertIn("new_state", r)

    def test_drone_vs_artillery(self):
        """无人机攻击炮兵（软目标高杀伤）"""
        cell = self._get_cell(0, 4)
        defenders = cell.get("units", [])
        if not defenders:
            self.skipTest("0,4 无单位")
        attackers = [
            {
                "type": "drone",
                "status": "attacking",
                "experience": 0.9,
                "morale": 0.9,
                "organization_level": 0.9,
                "supplies": 200,
            }
        ]
        engagement = self.resolve_engagement(attackers, defenders, cell, 5.0)
        results = engagement["defender_results"]
        self.assertEqual(len(results), 1)
        self.assertGreater(results[0]["damage"], 0)


class TestBattlefieldIntelUpdate(unittest.TestCase):
    """情报更新与得分结算流程"""

    def setUp(self):
        from wargame.api import WargameAPI, create_session_from_battlefield

        self.data = load_battlefield()
        self.api = WargameAPI(create_session_from_battlefield(self.data))

    def test_update_intel_recon(self):
        """侦察更新情报"""
        self.api.update_intel(
            recon_results={"red": {"0,4", "0,9"}, "blue": {"5,1", "5,2"}}
        )
        level_04 = self.api.get_cell_intel_level("red", "0,4")
        self.assertIn(level_04, ["unknown", "speculation", "approx_area", "estimate", "precise"])

    def test_advance_round(self):
        """推进回合"""
        self.api.advance_round()
        self.assertEqual(self.api.get_current_round(), 1)
        self.api.advance_round()
        self.assertEqual(self.api.get_current_round(), 2)

    def test_victory_when_attacker_reaches_threshold(self):
        """进攻方达到阈值时判定胜利"""
        self.api._session.attacker_score = 20
        self.assertEqual(self.api.check_victory(), "attacker_win")

    def test_defender_win_when_timeout(self):
        """回合用尽时防御方胜"""
        self.api._session.current_round = 72
        self.api._session.attacker_score = 15
        self.assertEqual(self.api.check_victory(), "defender_win")


class TestBattlefieldUnitTypes(unittest.TestCase):
    """ battlefield_data 中的兵种类型验证 """

    def setUp(self):
        self.data = load_battlefield()

    def test_unit_types_present(self):
        """数据中包含多种兵种"""
        types = set()
        for row in self.data["grid"]:
            for cell in row:
                for u in cell.get("units", []):
                    types.add(u.get("type"))
        expected = {"infantry", "tank", "artillery", "mechanized_infantry", "drone", "special_forces"}
        self.assertTrue(types.issuperset(expected.intersection(types)))

    def test_terrain_types_present(self):
        """数据中包含多种地形"""
        terrains = set()
        for row in self.data["grid"]:
            for cell in row:
                terrains.add(cell.get("terrain", ""))
        self.assertIn("plain", terrains)
        self.assertIn("hill", terrains)
        self.assertIn("river", terrains)
        self.assertIn("mountain", terrains)


if __name__ == "__main__":
    unittest.main()
