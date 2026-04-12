"""
智能体集成测试
测试工具集和智能体的基本功能（不需要 OpenAI API）
"""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from wargame.session import create_session_from_battlefield
from wargame.api import WargameAPI

try:
    import agno  # noqa: F401
    AGNO_AVAILABLE = True
except ImportError:
    AGNO_AVAILABLE = False


def load_test_api() -> WargameAPI:
    """加载测试战场数据并创建 API"""
    data_path = Path(__file__).parent / "data" / "battlefield_data.json"
    with open(data_path, encoding="utf-8") as f:
        battlefield = json.load(f)
    session = create_session_from_battlefield(battlefield)
    return WargameAPI(session)


@unittest.skipIf(not AGNO_AVAILABLE, "agno 未安装，跳过智能体相关测试")
class TestRefereeToolkit(unittest.TestCase):
    """裁判工具集测试"""
    
    def setUp(self):
        self.api = load_test_api()
        # 延迟导入以避免 agno 依赖问题
        from agents.referee_toolkit import RefereeToolkit
        self.toolkit = RefereeToolkit(self.api)
    
    def test_get_battlefield_status(self):
        """测试获取战场态势"""
        result = self.toolkit.get_battlefield_status()
        
        # 应该返回 JSON 字符串
        data = json.loads(result)
        
        self.assertIn("current_round", data)
        self.assertIn("max_rounds", data)
        self.assertIn("attacker_score", data)
        self.assertIn("red_units", data)
        self.assertIn("blue_units", data)
    
    def test_get_all_units_status(self):
        """测试获取所有单位状态"""
        result = self.toolkit.get_all_units_status()
        
        data = json.loads(result)
        
        self.assertIn("red_units", data)
        self.assertIn("blue_units", data)
        self.assertIsInstance(data["red_units"], list)
        self.assertIsInstance(data["blue_units"], list)
    
    def test_check_victory_condition(self):
        """测试检查胜负条件"""
        result = self.toolkit.check_victory_condition()
        
        data = json.loads(result)
        
        self.assertIn("status", data)
        self.assertIn("message", data)
        self.assertIn(data["status"], ["ongoing", "attacker_win", "defender_win"])
    
    def test_update_scores(self):
        """测试更新得分"""
        result = self.toolkit.update_scores()
        
        data = json.loads(result)
        
        self.assertIn("current_round", data)
        self.assertIn("total_attacker_score", data)
        self.assertIn("score_points", data)
    
    def test_advance_to_next_round(self):
        """测试推进回合"""
        old_round = self.api.get_current_round()
        
        result = self.toolkit.advance_to_next_round()
        
        data = json.loads(result)
        
        self.assertEqual(data["old_round"], old_round)
        self.assertEqual(data["new_round"], old_round + 1)
        self.assertEqual(self.api.get_current_round(), old_round + 1)
    
    def test_get_unit_details(self):
        """测试获取单位详情"""
        # 找一个单位 ID
        unit_id = list(self.api.session._real_units.keys())[0]
        
        result = self.toolkit.get_unit_details(unit_id)
        
        data = json.loads(result)
        
        self.assertIn("id", data)
        self.assertIn("type", data)
        self.assertIn("status", data)
    
    def test_get_cell_details(self):
        """测试获取格子详情"""
        # 找一个格子 ID
        cell_id = list(self.api.session.cells.keys())[0]
        
        result = self.toolkit.get_cell_details(cell_id)
        
        data = json.loads(result)
        
        self.assertIn("cell_id", data)
        self.assertIn("terrain", data)

    def test_resolve_round_combat_fortress_damage(self):
        """resolve_round_combat 后，被攻击格子的工事等级应下降"""
        data_path = Path(__file__).parent / "data" / "battlefield_data_2.json"
        with open(data_path, encoding="utf-8") as f:
            battlefield = json.load(f)
        session = create_session_from_battlefield(battlefield)
        api = WargameAPI(session)
        from agents.referee_toolkit import RefereeToolkit
        toolkit = RefereeToolkit(api)

        target_cell = "0,4"
        session.cells[target_cell]["fortress_level"] = 0.5
        old_fortress = 0.5

        # 设置红方 1坦克连 攻击 0,4
        for uid, unit in session._real_units.items():
            if unit.get("party") == "red" and unit.get("name") == "1坦克连":
                unit["status"] = "attacking"
                unit["_attack_target"] = target_cell
                break

        result = toolkit.resolve_round_combat()
        data = json.loads(result)

        self.assertIn("results", data)
        self.assertGreater(data["total_engagements"], 0)
        combat = data["results"][0]
        self.assertIn("fortress_damage", combat)
        self.assertIn("new_fortress_level", combat)
        self.assertGreater(combat["fortress_damage"], 0)
        new_fortress = session.cells[target_cell].get("fortress_level", 0)
        self.assertLess(new_fortress, old_fortress)
        self.assertAlmostEqual(new_fortress, combat["new_fortress_level"])


@unittest.skipIf(not AGNO_AVAILABLE, "agno 未安装，跳过智能体相关测试")
class TestStaffToolkit(unittest.TestCase):
    """参谋工具集测试"""
    
    def setUp(self):
        self.api = load_test_api()
        from agents.staff_toolkit import StaffToolkit
        self.red_toolkit = StaffToolkit(self.api, side="red")
        self.blue_toolkit = StaffToolkit(self.api, side="blue")
    
    def test_get_visible_situation_red(self):
        """测试红方获取可见态势"""
        result = self.red_toolkit.get_visible_situation()
        
        data = json.loads(result)
        
        self.assertEqual(data["side"], "red")
        self.assertIn("own_units", data)
        self.assertIn("enemy_units", data)
    
    def test_get_visible_situation_blue(self):
        """测试蓝方获取可见态势"""
        result = self.blue_toolkit.get_visible_situation()
        
        data = json.loads(result)
        
        self.assertEqual(data["side"], "blue")
    
    def test_get_my_units(self):
        """测试获取己方单位"""
        result = self.red_toolkit.get_my_units()
        
        data = json.loads(result)
        
        self.assertIsInstance(data, list)
        # 所有单位应该是红方的
        for unit in data:
            self.assertIn("id", unit)
            self.assertIn("type", unit)
            self.assertIn("status", unit)
    
    def test_get_score_status(self):
        """测试获取得分状态"""
        result = self.red_toolkit.get_score_status()
        
        data = json.loads(result)
        
        self.assertEqual(data["side"], "red")
        self.assertTrue(data["is_attacker"])  # 红方是进攻方
        self.assertIn("score_points", data)
        self.assertIn("strategy_hint", data)
    
    def test_get_cell_info(self):
        """测试获取格子信息"""
        cell_id = "0,0"
        
        result = self.red_toolkit.get_cell_info(cell_id)
        
        data = json.loads(result)
        
        if "error" not in data:
            self.assertIn("terrain", data)
            self.assertIn("intel_level", data)
    
    def test_order_standby_red(self):
        """测试红方下达待命指令"""
        # 找一个红方单位
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        self.assertIsNotNone(unit_id)
        
        result = self.red_toolkit.order_standby(unit_id)
        
        data = json.loads(result)
        
        self.assertIn("success", data)
    
    def test_order_defend_blue(self):
        """测试蓝方下达防御指令"""
        # 找一个蓝方单位并设为 ready_for_combat
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "blue":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        self.assertIsNotNone(unit_id)
        
        result = self.blue_toolkit.order_defend(unit_id)
        
        data = json.loads(result)
        
        self.assertIn("success", data)
        if data["success"]:
            self.assertEqual(data["new_status"], "defending")
    
    def test_order_march(self):
        """测试行军指令"""
        # 找一个红方单位
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        result = self.red_toolkit.order_march(unit_id, "5,5")
        
        data = json.loads(result)
        
        self.assertIn("success", data)
    
    def test_order_scout(self):
        """测试侦察指令"""
        # 找一个红方单位
        unit_id = None
        unit_cell = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                for cid, units in self.api.session._all_units_by_cell.items():
                    if unit in units:
                        unit_cell = cid
                        break
                break
        
        if unit_id and unit_cell:
            # 解析位置，侦察相邻格子
            row, col = map(int, unit_cell.split(","))
            target = f"{row};{col+1}"  # 使用分号分隔多个目标
            
            result = self.red_toolkit.order_scout(unit_id, f"{row},{col+1}")
            
            data = json.loads(result)
            
            self.assertIn("success", data)


class TestWargameAPIExtensions(unittest.TestCase):
    """WargameAPI 扩展功能测试"""
    
    def setUp(self):
        self.api = load_test_api()
    
    def test_execute_command(self):
        """测试执行指令接口"""
        # 找一个红方单位
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        result = self.api.execute_command("red", "standby", unit_id)
        
        self.assertIn("success", result)
        self.assertIn("message", result)
    
    def test_get_available_commands(self):
        """测试获取可用指令列表"""
        commands = self.api.get_available_commands()
        
        self.assertIn("standby", commands)
        self.assertIn("defend", commands)
        self.assertIn("attack", commands)
        self.assertIn("march", commands)
        self.assertEqual(len(commands), 8)
    
    def test_get_unit_info_own(self):
        """测试获取己方单位信息"""
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        info = self.api.get_unit_info("red", unit_id)
        
        self.assertIsNotNone(info)
        self.assertEqual(info["id"], unit_id)
        self.assertIn("status", info)
        self.assertIn("morale", info)
    
    def test_get_cell_info(self):
        """测试获取格子信息"""
        cell_id = list(self.api.session.cells.keys())[0]
        
        info = self.api.get_cell_info("red", cell_id)
        
        self.assertIsNotNone(info)
        self.assertIn("terrain", info)
        self.assertIn("intel_level", info)
    
    def test_get_all_units(self):
        """测试获取所有单位"""
        all_units = self.api.get_all_units()
        red_units = self.api.get_all_units(side="red")
        blue_units = self.api.get_all_units(side="blue")
        
        self.assertEqual(len(all_units), len(red_units) + len(blue_units))
    
    def test_get_battlefield_summary(self):
        """测试获取战场摘要"""
        summary = self.api.get_battlefield_summary()
        
        self.assertIn("current_round", summary)
        self.assertIn("red_units", summary)
        self.assertIn("blue_units", summary)
        self.assertIn("score_points", summary)
    
    def test_get_reachable_cells(self):
        """测试获取可达格子"""
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        cells = self.api.get_reachable_cells("red", unit_id)
        
        self.assertIsInstance(cells, list)
    
    def test_get_attackable_cells(self):
        """测试获取可攻击格子"""
        unit_id = None
        for uid, unit in self.api.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        cells = self.api.get_attackable_cells("red", unit_id)
        
        self.assertIsInstance(cells, list)


@unittest.skipIf(not AGNO_AVAILABLE, "agno 未安装，跳过智能体相关测试")
class TestOrchestratorSetup(unittest.TestCase):
    """推演编排器设置测试（不实际调用 LLM）"""
    
    def test_orchestrator_init(self):
        """测试编排器初始化"""
        from agents.wargame_orchestrator import WargameOrchestrator
        
        data_path = Path(__file__).parent / "data" / "battlefield_data.json"
        
        # Mock OpenAI 调用
        with patch('agno.models.openai.OpenAILike'):
            orchestrator = WargameOrchestrator(
                battlefield_path=str(data_path),
                model_id="gpt-4",
                verbose=False
            )
            
            self.assertIsNotNone(orchestrator.api)
            self.assertIsNotNone(orchestrator.referee)
            self.assertIsNotNone(orchestrator.red_staff)
            self.assertIsNotNone(orchestrator.blue_staff)
            self.assertEqual(len(orchestrator.history), 0)
    
    def test_orchestrator_get_summary(self):
        """测试获取推演摘要"""
        from agents.wargame_orchestrator import WargameOrchestrator
        
        data_path = Path(__file__).parent / "data" / "battlefield_data.json"
        
        with patch('agno.models.openai.OpenAILike'):
            orchestrator = WargameOrchestrator(
                battlefield_path=str(data_path),
                verbose=False
            )
            
            summary = orchestrator.get_summary()
            
            self.assertIn("current_round", summary)
            self.assertIn("victory_status", summary)


if __name__ == "__main__":
    unittest.main()
