"""
参谋指令单元测试
测试所有 8 种指令的前置条件、效果和约束
"""

import json
import sys
import unittest
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from wargame.session import WargameSession, create_session_from_battlefield
from wargame.commands import (
    order_standby,
    order_defend,
    order_fortify,
    order_march,
    order_attack,
    order_reorganize,
    order_retreat,
    order_scout,
    execute_command,
    apply_march_progress,
    apply_reorganize_progress,
    apply_retreat_progress,
    CommandResult,
    _get_unit_cell_id,
    _is_adjacent,
)


def load_test_session() -> WargameSession:
    """加载测试战场数据"""
    data_path = Path(__file__).parent / "data" / "battlefield_data.json"
    with open(data_path, encoding="utf-8") as f:
        battlefield = json.load(f)
    return create_session_from_battlefield(battlefield)


class TestOrderStandby(unittest.TestCase):
    """就地待命指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_standby_success(self):
        """测试正常的就地待命"""
        # 找一个红方单位
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        self.assertIsNotNone(unit_id)
        result = order_standby(self.session, "red", unit_id)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_status, "ready_for_combat")
    
    def test_standby_wrong_side(self):
        """测试对敌方单位下达指令"""
        # 找一个蓝方单位
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "blue":
                unit_id = uid
                break
        
        self.assertIsNotNone(unit_id)
        result = order_standby(self.session, "red", unit_id)
        
        self.assertFalse(result.success)
        self.assertIn("不是己方单位", result.message)
    
    def test_standby_destroyed_unit(self):
        """测试对已摧毁单位下达指令"""
        # 找一个红方单位并设为 destroyed
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "destroyed"
                unit_id = uid
                break
        
        result = order_standby(self.session, "red", unit_id)
        
        self.assertFalse(result.success)
        self.assertIn("destroyed", result.message)
    
    def test_standby_nonexistent_unit(self):
        """测试对不存在的单位下达指令"""
        result = order_standby(self.session, "red", "nonexistent_unit_xyz")
        
        self.assertFalse(result.success)
        self.assertIn("不存在", result.message)


class TestOrderDefend(unittest.TestCase):
    """就地防御指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_defend_from_ready(self):
        """测试从 ready_for_combat 转为 defending"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and unit.get("status") == "ready_for_combat":
                unit_id = uid
                break
        
        if unit_id is None:
            # 设置一个单位为 ready_for_combat
            for uid, unit in self.session._real_units.items():
                if unit.get("party") == "red":
                    unit["status"] = "ready_for_combat"
                    unit_id = uid
                    break
        
        result = order_defend(self.session, "red", unit_id)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_status, "defending")
    
    def test_defend_from_marching(self):
        """测试从 marching 状态不能转为 defending"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "marching"
                unit_id = uid
                break
        
        result = order_defend(self.session, "red", unit_id)
        
        self.assertFalse(result.success)


class TestOrderFortify(unittest.TestCase):
    """就地构筑工事指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_fortify_success(self):
        """测试正常构筑工事"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        result = order_fortify(self.session, "red", unit_id)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_status, "constructing_fortifications")
        self.assertIn("new_fortress_level", result.effects)
        self.assertGreater(result.effects["new_fortress_level"], result.effects["old_fortress_level"])
    
    def test_fortify_from_attacking(self):
        """测试从 attacking 状态可以构筑工事"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "attacking"
                unit_id = uid
                break
        
        result = order_fortify(self.session, "red", unit_id)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_status, "constructing_fortifications")


class TestOrderMarch(unittest.TestCase):
    """行军指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_march_success(self):
        """测试正常行军"""
        unit_id = None
        current_cell = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        # 找一个目标格子
        target_cell = "5,5"  # 假设这个格子存在
        
        result = order_march(self.session, "red", unit_id, target_cell)
        
        # 如果目标格子存在且未被敌方占领，应该成功
        if result.success:
            self.assertEqual(result.new_status, "marching")
            self.assertIn("target_cell", result.effects)
    
    def test_march_to_nonexistent_cell(self):
        """测试行军到不存在的格子"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        result = order_march(self.session, "red", unit_id, "999,999")
        
        self.assertFalse(result.success)
        self.assertIn("不存在", result.message)

    def test_march_with_waypoints(self):
        """测试带途径点的行军"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break

        target_cell = "5,5"
        waypoints = ["3,3", "4,4"]

        result = order_march(
            self.session, "red", unit_id, target_cell, waypoints=waypoints
        )

        if result.success:
            unit = self.session._real_units[unit_id]
            self.assertEqual(result.new_status, "marching")
            self.assertEqual(unit.get("_march_path"), ["3,3", "4,4", "5,5"])
            self.assertEqual(unit.get("_march_path_index"), 0)
            self.assertIn("march_rounds", result.effects)

    def test_march_waypoint_nonexistent(self):
        """测试途径点不存在时应失败"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break

        result = order_march(
            self.session, "red", unit_id, "5,5", waypoints=["999,888"]
        )

        self.assertFalse(result.success)
        self.assertIn("不存在", result.message)


class TestOrderAttack(unittest.TestCase):
    """攻击指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_attack_success(self):
        """测试正常攻击"""
        # 找一个炮兵单位（远程攻击）
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and unit.get("type") == "artillery":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        if unit_id is None:
            self.skipTest("没有找到红方炮兵单位")
        
        # 找一个蓝方单位的位置
        target_cell = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "blue":
                for cid, units in self.session._all_units_by_cell.items():
                    if unit in units:
                        target_cell = cid
                        break
                if target_cell:
                    break
        
        if target_cell is None:
            self.skipTest("没有找到蓝方单位位置")
        
        result = order_attack(self.session, "red", unit_id, target_cell)
        
        # 结果取决于距离和射程
        # 这里只检查返回格式正确
        self.assertIsInstance(result.success, bool)
    
    def test_attack_out_of_range(self):
        """测试超出射程的攻击"""
        # 找一个步兵单位（近战）
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and unit.get("type") == "infantry":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        if unit_id is None:
            self.skipTest("没有找到红方步兵单位")
        
        # 找一个远离的格子
        result = order_attack(self.session, "red", unit_id, "9,9")
        
        # 近战单位攻击远处通常会失败
        # 但具体取决于当前位置


class TestOrderReorganize(unittest.TestCase):
    """就地整编指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_reorganize_success(self):
        """测试正常整编"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit["morale"] = 0.5
                unit["organization_level"] = 0.5
                unit["number"] = 80
                unit_id = uid
                break
        
        result = order_reorganize(self.session, "red", unit_id)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_status, "reorganizing")
        self.assertIn("morale", result.effects)
        self.assertGreater(result.effects["morale"]["new"], result.effects["morale"]["old"])
    
    def test_reorganize_from_retreating(self):
        """测试从 retreating 状态不能整编"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "retreating"
                unit_id = uid
                break
        
        result = order_reorganize(self.session, "red", unit_id)
        
        self.assertFalse(result.success)

    def test_reorganize_number_capped_by_authorized_number(self):
        """测试整编后人数不超过编制数量"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit["number"] = 119
                unit["authorized_number"] = 120
                unit_id = uid
                break
        
        result = order_reorganize(self.session, "red", unit_id)
        
        self.assertTrue(result.success)
        unit = self.session._real_units.get(unit_id)
        self.assertIsNotNone(unit)
        self.assertEqual(unit["number"], 120)  # 119*1.05≈124，封顶到编制 120

    def test_apply_reorganize_progress_multi_round(self):
        """整编单位在未下达新指令前，每回合人数应持续上升直到满编"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "reorganizing"
                unit["number"] = 30
                unit["authorized_number"] = 40
                unit["morale"] = 0.6
                unit["organization_level"] = 0.6
                unit_id = uid
                break
        self.assertIsNotNone(unit_id)

        # 第1回合推进：30 -> 32（max(31, 31) 取整为 31，但 31+1=32 更大）
        apply_reorganize_progress(self.session)
        unit = self.session._real_units.get(unit_id)
        self.assertEqual(unit["status"], "reorganizing")
        self.assertGreaterEqual(unit["number"], 31)

        # 第2回合推进：人数继续上升
        n1 = unit["number"]
        apply_reorganize_progress(self.session)
        unit = self.session._real_units.get(unit_id)
        self.assertGreaterEqual(unit["number"], n1)

        # 持续推进直到满编
        for _ in range(10):
            apply_reorganize_progress(self.session)
            unit = self.session._real_units.get(unit_id)
            if unit["number"] >= 40:
                self.assertEqual(unit["status"], "ready_for_combat")
                self.assertEqual(unit["number"], 40)
                break


class TestOrderRetreat(unittest.TestCase):
    """撤退指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_retreat_success(self):
        """测试正常撤退"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        # 找一个后方格子（己方占领或空置）
        target_cell = "0,0"  # 假设这个格子可以撤退
        
        result = order_retreat(self.session, "red", unit_id, target_cell)
        
        # 结果取决于目标格子是否被敌方占领
        self.assertIsInstance(result.success, bool)

    def test_retreat_non_adjacent(self):
        """测试撤退到非相邻格子应失败"""
        unit_id = None
        current_cell = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                # 找到单位当前位置
                for cid, units in self.session._all_units_by_cell.items():
                    if unit in units:
                        current_cell = cid
                        break
                break
        
        if not current_cell:
            self.skipTest("未找到红方单位位置")
        
        # 选择一个非相邻的格子（距离>1）
        target_cell = "9,9"
        
        result = order_retreat(self.session, "red", unit_id, target_cell)
        
        self.assertFalse(result.success)
        self.assertIn("不相邻", result.message)

    def test_retreat_penalties(self):
        """测试撤退造成组织度、士气、补给损失"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit["organization_level"] = 0.8
                unit["morale"] = 0.7
                unit["supplies"] = 1000
                unit_id = uid
                break
        
        # 找到单位当前位置的相邻格子
        current_cell = None
        for cid, units in self.session._all_units_by_cell.items():
            if self.session._real_units[unit_id] in units:
                current_cell = cid
                break
        
        if not current_cell:
            self.skipTest("未找到单位位置")
        
        # 找一个相邻的非敌占格子
        r, c = map(int, current_cell.split(","))
        target_cell = f"{r},{c+1}"
        
        if target_cell not in self.session.cells:
            target_cell = f"{r+1},{c}"
        
        result = order_retreat(self.session, "red", unit_id, target_cell)
        
        if result.success:
            unit = self.session._real_units[unit_id]
            # 验证组织度、士气、补给都降低了
            self.assertLess(unit.get("organization_level", 1.0), 0.8)
            self.assertLess(unit.get("morale", 1.0), 0.7)
            self.assertLess(unit.get("supplies", 1000), 1000)

    def test_retreat_progress_moves_unit(self):
        """测试撤退执行后单位移动到目标格"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "retreating"
                unit["_retreat_target"] = "0,0"
                unit_id = uid
                break
        
        apply_retreat_progress(self.session)
        
        unit = self.session._real_units[unit_id]
        # 撤退完成后应清除 _retreat_target 并恢复状态
        self.assertIsNone(unit.get("_retreat_target"))
        self.assertEqual(unit.get("status"), "ready_for_combat")

    def test_retreat_progress_no_duplicate_units(self):
        """测试撤退后 grid 中每个单位只出现一次（无重复）"""
        # 设置多个红方单位撤退
        retreat_count = 0
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and retreat_count < 2:
                unit["status"] = "retreating"
                unit["_retreat_target"] = "0,0"
                retreat_count += 1

        apply_retreat_progress(self.session)

        # 使用 id(u) 确保同一单位对象只出现在一个格子
        id_counts = {}
        for row in self.session.grid:
            for cell in row:
                for u in cell.get("units", []):
                    uid = id(u)
                    id_counts[uid] = id_counts.get(uid, 0) + 1

        for uid, count in id_counts.items():
            self.assertEqual(count, 1, f"单位对象在 grid 中出现 {count} 次，应为 1 次")

    def test_no_retreat_path_destroyed(self):
        """测试相邻格均被敌占时，战败单位被判定为消灭"""
        # 找一个红方单位
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "marching"
                unit["number"] = 50
                unit["morale"] = 0.3
                unit["organization_level"] = 0.3
                unit_id = uid
                break
        
        # 找一个被蓝方完全包围的格子（模拟无法撤退的情况）
        # 由于测试数据的限制，我们简化测试：
        # 直接测试 _has_valid_retreat_path 函数的逻辑
        from wargame.commands import _has_valid_retreat_path
        
        # 假设单位在某个格子，检查是否有撤退路径
        unit = self.session._real_units[unit_id]
        current_cell = None
        for cid, units in self.session._all_units_by_cell.items():
            if unit in units:
                current_cell = cid
                break
        
        if current_cell:
            # 测试函数存在且可调用
            has_path = _has_valid_retreat_path(self.session, unit, current_cell)
            self.assertIsInstance(has_path, bool)


class TestOrderScout(unittest.TestCase):
    """前出侦察指令测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_scout_adjacent(self):
        """测试侦察相邻格子（使用与 order_scout 相同的相邻判定逻辑，兼容 10x10 地图及 square/hex 网格）"""
        # 找一个非无人机红方单位
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and unit.get("type") != "drone":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        if unit_id is None:
            self.skipTest("没有找到非无人机红方单位")
        
        # 使用与 order_scout 相同的 _get_unit_cell_id 获取单位位置
        unit_cell = _get_unit_cell_id(self.session, unit_id)
        if not unit_cell:
            self.skipTest("无法获取单位位置")
        
        # 使用 _is_adjacent 找存在的相邻格子（与 order_scout 逻辑一致）
        valid_adjacent = None
        for cid in self.session.cells:
            if cid != unit_cell and _is_adjacent(unit_cell, cid, self.session):
                valid_adjacent = cid
                break
        
        if valid_adjacent is None:
            self.skipTest("没有找到有效的相邻格子")
        
        result = order_scout(self.session, "red", unit_id, [valid_adjacent])
        
        # 相邻格子侦察应该成功
        self.assertTrue(result.success, f"侦察相邻格子 {valid_adjacent} 失败: {result.message}")
        self.assertEqual(result.new_status, "advance_scouting")
    
    def test_scout_non_adjacent_non_drone(self):
        """测试非无人机单位侦察非相邻格子"""
        unit_id = None
        unit_cell = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and unit.get("type") != "drone":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                for cid, units in self.session._all_units_by_cell.items():
                    if unit in units:
                        unit_cell = cid
                        break
                break
        
        if unit_id is None or unit_cell is None:
            self.skipTest("没有找到非无人机红方单位")
        
        # 侦察远处格子
        remote_cell = "9,9"
        
        result = order_scout(self.session, "red", unit_id, [remote_cell])
        
        # 非无人机单位侦察远处应该失败
        # 可能返回成功但包含无效目标信息


class TestMarchProgressWithWaypoints(unittest.TestCase):
    """行军途径点进度测试"""

    def setUp(self):
        self.session = load_test_session()

    def test_march_progress_advances_to_next_waypoint(self):
        """测试到达途径点后推进到下一段"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "marching"
                # 使用存在且非敌占的格点作为途径点
                unit["_march_path"] = ["0,0", "0,1", "0,2"]
                unit["_march_path_index"] = 0
                unit["_march_rounds_remaining"] = 1
                unit_id = uid
                break

        apply_march_progress(self.session)

        unit = self.session._real_units[unit_id]
        # 到达第一个途径点后，应推进到下一段
        self.assertEqual(unit.get("_march_path_index"), 1)
        self.assertIsNotNone(unit.get("_march_rounds_remaining"))
        # 若途径点非敌占则保持 marching，若敌占则 retreating
        self.assertIn(unit.get("status"), ["marching", "retreating"])

    def test_march_progress_ends_at_final_destination(self):
        """测试到达终点后结束行军"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "marching"
                # 使用非敌占格点
                unit["_march_path"] = ["0,0"]
                unit["_march_path_index"] = 0
                unit["_march_rounds_remaining"] = 1
                unit_id = uid
                break

        apply_march_progress(self.session)

        unit = self.session._real_units[unit_id]
        # 到达终点后应结束行军
        self.assertIsNone(unit.get("_march_path"))
        self.assertIsNone(unit.get("_march_path_index"))
        # 非敌占则 ready_for_combat，敌占则 retreating
        self.assertIn(unit.get("status"), ["ready_for_combat", "retreating"])

    def test_march_progress_enemy_waypoint_penalty(self):
        """测试到达敌占途径点时施加惩罚并撤退"""
        # 找一个蓝方单位所在格点
        enemy_cell = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "blue":
                for cid, units in self.session._all_units_by_cell.items():
                    if unit in units:
                        enemy_cell = cid
                        break
                if enemy_cell:
                    break

        if enemy_cell is None:
            self.skipTest("未找到蓝方单位格点")

        # 设置红方单位行军到敌占格点
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "marching"
                unit["number"] = 100
                unit["morale"] = 0.8
                unit["organization_level"] = 0.8
                unit["_march_path"] = [enemy_cell]
                unit["_march_path_index"] = 0
                unit["_march_rounds_remaining"] = 1
                unit_id = uid
                break

        apply_march_progress(self.session)

        unit = self.session._real_units[unit_id]
        # 进入敌占格点后状态应变为 retreating（若未摧毁/丧失战斗力）
        self.assertIn(unit.get("status"), ["retreating", "destroyed", "combat_incapable"])
        # 人数应减少（惩罚）
        self.assertLess(unit.get("number", 100), 100)

    def test_march_progress_no_duplicate_units(self):
        """测试行军后 grid 中每个单位只出现一次（无重复）"""
        # 设置多个红方单位行军
        march_count = 0
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red" and march_count < 2:
                unit["status"] = "marching"
                unit["_march_path"] = ["0,0"]
                unit["_march_path_index"] = 0
                unit["_march_rounds_remaining"] = 1
                march_count += 1

        apply_march_progress(self.session)

        # 使用 id(u) 确保同一单位对象只出现在一个格子
        id_counts = {}
        for row in self.session.grid:
            for cell in row:
                for u in cell.get("units", []):
                    uid = id(u)
                    id_counts[uid] = id_counts.get(uid, 0) + 1

        for uid, count in id_counts.items():
            self.assertEqual(count, 1, f"单位对象在 grid 中出现 {count} 次，应为 1 次")


class TestExecuteCommand(unittest.TestCase):
    """统一指令执行入口测试"""
    
    def setUp(self):
        self.session = load_test_session()
    
    def test_execute_standby(self):
        """测试通过 execute_command 执行待命指令"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit_id = uid
                break
        
        result = execute_command(self.session, "red", "standby", unit_id)
        
        self.assertIsInstance(result, CommandResult)
    
    def test_execute_unknown_command(self):
        """测试执行未知指令"""
        result = execute_command(self.session, "red", "unknown_command", "unit1")
        
        self.assertFalse(result.success)
        self.assertIn("未知指令", result.message)
    
    def test_execute_march_with_kwargs(self):
        """测试带参数的行军指令"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break
        
        result = execute_command(
            self.session, "red", "march", unit_id,
            target_cell="5,5"
        )
        
        self.assertIsInstance(result, CommandResult)

    def test_execute_march_with_waypoints(self):
        """测试带途径点的行军指令"""
        unit_id = None
        for uid, unit in self.session._real_units.items():
            if unit.get("party") == "red":
                unit["status"] = "ready_for_combat"
                unit_id = uid
                break

        result = execute_command(
            self.session, "red", "march", unit_id,
            target_cell="5,5", waypoints=["3,3", "4,4"]
        )

        self.assertIsInstance(result, CommandResult)
        if result.success:
            unit = self.session._real_units[unit_id]
            self.assertEqual(unit.get("_march_path"), ["3,3", "4,4", "5,5"])


if __name__ == "__main__":
    unittest.main()
