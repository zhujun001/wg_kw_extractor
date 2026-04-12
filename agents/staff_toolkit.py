"""
参谋工具集
提供参谋智能体所需的战场感知和指令下达功能
"""

import json
from typing import Any, Dict, List, Optional

from agno.tools import Toolkit

from wargame.api import WargameAPI


class StaffToolkit(Toolkit):
    """
    参谋工具集
    
    提供己方视角的战场信息查询和指令下达功能
    通过 side 参数区分红方/蓝方
    """
    
    def __init__(self, api: WargameAPI, side: str):
        """
        初始化参谋工具集
        
        Args:
            api: WargameAPI 实例
            side: 阵营 ("red" 或 "blue")
        """
        self.api = api
        self.side = side
        tools = [
            self.get_visible_situation,
            self.get_my_units,
            self.get_weather,
            self.get_unit_details,
            self.get_score_status,
            self.get_reachable_cells,
            self.get_attackable_cells,
            self.get_cell_info,
            self.order_standby,
            self.order_defend,
            self.order_fortify,
            self.order_march,
            self.order_attack,
            self.order_reorganize,
            self.order_retreat,
            self.order_scout,
        ]
        super().__init__(name=f"{side}_staff_tools", tools=tools)
    
    # =========================================================================
    # 战场感知工具
    # =========================================================================
    
    def get_visible_situation(self) -> str:
        """
        获取己方可见的战场态势
        
        返回己方单位列表和可见的敌方单位列表（受战场迷雾影响）
        """
        visible = self.api.get_visible_units(self.side)
        
        # 添加当前回合信息
        result = {
            "current_round": self.api.get_current_round(),
            "max_rounds": self.api.get_max_rounds(),
            "side": self.side,
            "own_units": visible.get("own", []),
            "enemy_units": visible.get("enemy", []),
            "summary": {
                "own_count": len(visible.get("own", [])),
                "visible_enemy_count": len(visible.get("enemy", [])),
            }
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def get_my_units(self) -> str:
        """
        获取己方所有单位列表
        
        返回己方单位的 ID、类型、状态、位置等信息
        """
        units = self.api.get_my_units(self.side)
        
        # 简化输出，只保留关键信息
        simplified = [
            {
                "id": u["id"],
                "name": u.get("name", u["id"]),
                "type": u["type"],
                "status": u["status"],
                "cell_id": u["cell_id"],
                "organization": u.get("organization_level", 0.5),
                "morale": u.get("morale", 0.5),
                "number": u.get("number", 100),
            }
            for u in units
        ]
        
        return json.dumps(simplified, ensure_ascii=False, indent=2)

    def get_weather(self) -> str:
        """
        获取天气信息。

        返回：
        - weather_current: 当前回合天气（weather, wind_level）
        - weather_forecast_next_3: 未来 3 回合天气预报

        天气类型示例：clear（晴）、cloudy（多云）、overcast（阴）、fog（雾）、
        light_rain（小雨）、heavy_rain（大雨）、light_snow（小雪）、heavy_snow（大雪）、freezing（严寒）
        """
        data = self.api.get_weather()
        return json.dumps(data, ensure_ascii=False, indent=2)

    def get_unit_details(self, unit_id: str) -> str:
        """
        获取指定单位的详细信息
        
        Args:
            unit_id: 单位 ID 或名称
            
        Returns:
            单位详细信息（己方单位返回完整信息，敌方单位返回估计信息）
        """
        info = self.api.get_unit_info(self.side, unit_id)
        
        if info is None:
            return json.dumps({
                "error": f"无法获取单位 {unit_id} 的信息（可能是未知单位）"
            }, ensure_ascii=False)
        
        return json.dumps(info, ensure_ascii=False, indent=2)
    
    def get_score_status(self) -> str:
        """
        获取得分点和当前得分情况
        
        返回所有得分点的位置、分值和占领状态
        """
        score_points = self.api.get_score_points_config()
        captured = list(self.api.session.captured_score_points)
        
        # 判断己方是进攻方还是防御方
        is_attacker = self.side == self.api.session.attacker_side
        
        result = {
            "side": self.side,
            "is_attacker": is_attacker,
            "current_round": self.api.get_current_round(),
            "max_rounds": self.api.get_max_rounds(),
            "attacker_score": self.api.get_attacker_score(),
            "victory_threshold": self.api.session.victory_threshold,
            "score_points": [
                {
                    "cell_id": cid,
                    "value": pts,
                    "captured": cid in captured,
                    "occupied_by_own": self.api.is_cell_occupied_by_side(cid, self.side),
                }
                for cid, pts in score_points.items()
            ]
        }
        
        # 添加目标提示
        if is_attacker:
            uncaptured_value = sum(
                pts for cid, pts in score_points.items() if cid not in captured
            )
            result["strategy_hint"] = f"作为进攻方，需要在剩余 {result['max_rounds'] - result['current_round']} 回合内占领总计 {result['victory_threshold'] - result['attacker_score']} 分的得分点"
            result["uncaptured_total_value"] = uncaptured_value
        else:
            result["strategy_hint"] = f"作为防御方，需要守住得分点直到 {result['max_rounds']} 回合结束，当前进攻方得分 {result['attacker_score']}/{result['victory_threshold']}"
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def get_reachable_cells(self, unit_id: str) -> str:
        """
        获取指定单位可达的格子列表
        
        Args:
            unit_id: 单位 ID 或名称
            
        Returns:
            可达格子列表（考虑行军速度和敌方占领情况）
        """
        cells = self.api.get_reachable_cells(self.side, unit_id)
        
        return json.dumps({
            "unit_id": unit_id,
            "reachable_cells": cells,
            "count": len(cells)
        }, ensure_ascii=False, indent=2)
    
    def get_attackable_cells(self, unit_id: str) -> str:
        """
        获取指定单位可攻击的格子列表
        
        Args:
            unit_id: 单位 ID 或名称
            
        Returns:
            可攻击格子列表（考虑射程和敌方存在）
        """
        cells = self.api.get_attackable_cells(self.side, unit_id)
        
        return json.dumps({
            "unit_id": unit_id,
            "attackable_cells": cells,
            "count": len(cells)
        }, ensure_ascii=False, indent=2)
    
    def get_cell_info(self, cell_id: str) -> str:
        """
        获取指定格子的信息
        
        Args:
            cell_id: 格子 ID（格式 "row,col"，如 "3,5"）
            
        Returns:
            格子和邻近格子信息（地形、工事、占领情况、部队（存在战争迷雾）等）
        """
        info = self.api.get_cell_info(self.side, cell_id)
        
        if info is None:
            return json.dumps({
                "error": f"格子 {cell_id} 不存在"
            }, ensure_ascii=False)
        
        return json.dumps(info, ensure_ascii=False, indent=2)
    
    # =========================================================================
    # 指令下达工具
    # =========================================================================
    
    def order_standby(self, unit_id: str) -> str:
        """
        下达就地待命指令
        
        使单位进入待命状态，准备接受新命令
        
        Args:
            unit_id: 己方单位 ID 或名称
            
        前置条件：单位状态不能是 destroyed 或 retreating
        效果：单位状态变为 ready_for_combat
        """
        result = self.api.execute_command(self.side, "standby", unit_id)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_defend(self, unit_id: str) -> str:
        """
        下达就地防御指令
        
        使单位进入防御状态，提高防御效果
        
        Args:
            unit_id: 己方单位 ID 或名称
            
        前置条件：单位状态必须是 ready_for_combat 或 defending
        效果：单位状态变为 defending
        """
        result = self.api.execute_command(self.side, "defend", unit_id)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_fortify(self, unit_id: str) -> str:
        """
        下达就地构筑工事指令
        
        使单位开始构筑工事，提高所在格子的防御等级
        
        Args:
            unit_id: 己方单位 ID 或名称
            
        前置条件：单位状态必须是 ready_for_combat
        效果：
        - 所在格子的 fortress_level 提升
        - 单位状态变为 constructing_fortifications
        """
        result = self.api.execute_command(self.side, "fortify", unit_id)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_march(
        self, unit_id: str, target_cell: str, waypoints: Optional[List[str]] = None
    ) -> str:
        """
        下达行军指令
        
        命令单位按途径点依次行军至目标格子
        
        Args:
            unit_id: 己方单位 ID 或名称
            target_cell: 目标格子 ID（格式 "row,col"，如 "3,5"）
            waypoints: 可选途径点列表（按顺序经过的格子 ID）
            
        前置条件：单位状态必须是 ready_for_combat 或 marching
        效果：单位状态变为 marching，按 waypoints + [target_cell] 行军
        """
        result = self.api.execute_command(
            self.side, "march", unit_id,
            target_cell=target_cell, waypoints=waypoints or []
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_attack(self, unit_id: str, target_cell: str) -> str:
        """
        下达攻击指令
        
        命令单位攻击目标格子中的敌方单位
        
        Args:
            unit_id: 己方单位 ID 或名称
            target_cell: 目标格子 ID（格式 "row,col"，如 "3,5"）
            
        前置条件：单位状态必须是 ready_for_combat、attacking 或 advance_scouting
        约束：
        - 距离不能超过单位的作战半径
        - 不能攻击只有己方单位的格子
        效果：单位状态变为 attacking，设置攻击目标
        """
        result = self.api.execute_command(
            self.side, "attack", unit_id, target_cell=target_cell
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_reorganize(self, unit_id: str) -> str:
        """
        下达就地整编指令
        
        使单位进行整编，恢复士气、组织度和人员数量
        
        Args:
            unit_id: 己方单位 ID 或名称
            
        前置条件：单位状态不能是 retreating 或 destroyed
        效果：
        - 士气恢复 0.1
        - 组织度恢复 0.1
        - 人员数量恢复 5%
        - 单位状态变为 reorganizing
        """
        result = self.api.execute_command(self.side, "reorganize", unit_id)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_retreat(self, unit_id: str, target_cell: str) -> str:
        """
        下达撤退指令
        
        命令单位向后方格子撤退
        
        Args:
            unit_id: 己方单位 ID 或名称
            target_cell: 撤退目的地格子 ID（格式 "row,col"，如 "3,5"）
            
        前置条件：单位状态不能是 destroyed
        约束：撤退目的地不能被敌方占据
        效果：单位状态变为 retreating，设置撤退目标
        """
        result = self.api.execute_command(
            self.side, "retreat", unit_id, target_cell=target_cell
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def order_scout(self, unit_id: str, target_cells: str) -> str:
        """
        下达前出侦察指令
        
        命令单位对指定格子进行侦察，提高敌情收集效率
        
        Args:
            unit_id: 己方单位 ID 或名称
            target_cells: 目标格子列表，多个格子用逗号分隔（如 "3,5;4,5;5,5" 表示三个格子）
            
        前置条件：单位状态必须是 ready_for_combat、attacking、defending、marching 或 advance_scouting
        约束：非无人机单位只能侦察相邻的格子
        效果：
        - 对目标格子的情报等级提升
        - 单位状态变为 advance_scouting
        """
        # 解析目标格子列表
        cells = [c.strip() for c in target_cells.split(";") if c.strip()]
        
        result = self.api.execute_command(
            self.side, "scout", unit_id, target_cells=cells
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
