"""
裁判工具集
提供裁判智能体所需的全局视角工具
"""

import json
from typing import Any, Dict, List, Set, Union

from agno.tools import Toolkit

from wargame.api import WargameAPI, resolve_engagement

# 地形中文名
_TERRAIN_NAMES = {
    "plain": "平原", "hill": "丘陵", "mountain": "山地",
    "highland": "高地", "river": "河流", "jungle": "丛林", "forest": "森林",
}
# 单位状态中文名
_STATUS_NAMES = {
    "ready_for_combat": "准备战斗", "defending": "防御",
    "constructing_fortifications": "构筑工事", "marching": "行军",
    "attacking": "进攻", "retreating": "撤退", "reorganizing": "整编",
    "advance_scouting": "前出侦察", "destroyed": "已摧毁",
    "combat_incapable": "丧失战斗力",
}
# 兵种中文名
_UNIT_TYPE_NAMES = {
    "infantry": "步兵", "mechanized_infantry": "机械化步兵", "tank": "坦克",
    "special_forces": "特种部队", "artillery": "炮兵", "drone": "无人机",
    "air_defense": "防空", "electronic_warfare": "电子战",
}


def format_combat_result_for_display(combat_result: Union[str, Dict]) -> str:
    """
    将战斗结算 JSON 转为人类可读的 Markdown 文本
    """
    if isinstance(combat_result, str):
        try:
            data = json.loads(combat_result)
        except (json.JSONDecodeError, TypeError):
            return combat_result
    else:
        data = combat_result

    round_num = data.get("round", 0)
    total = data.get("total_engagements", 0)
    results = data.get("results", [])

    lines = [
        f"## 第 {round_num + 1} 回合战斗结算",
        "",
        f"本回合共发生 **{total}** 场交战。",
        "",
    ]

    if total == 0:
        lines.append("没有发生战斗冲突。")
        return "\n".join(lines)

    for i, eng in enumerate(results, 1):
        target = eng.get("target_cell", "?")
        attackers = eng.get("attackers", [])
        defenders = eng.get("defenders", [])
        terrain_info = eng.get("terrain", {})
        terrain_type = terrain_info.get("terrain", "plain")
        terrain_cn = _TERRAIN_NAMES.get(terrain_type, terrain_type)
        fortress = terrain_info.get("fortress_level", 0)
        msg = eng.get("message", "")

        lines.append(f"### 交战 {i}：格子 {target}（{terrain_cn}）")
        lines.append("")
        lines.append(f"- **攻击方**：{', '.join(attackers)}")
        lines.append(f"- **防御方**：{', '.join(defenders)}")
        if fortress and fortress > 0:
            lines.append(f"- **工事等级**：{fortress:.2f}")
        if msg:
            lines.append(f"- **说明**：{msg}")
        err = eng.get("error")
        if err:
            lines.append(f"- **错误**：{err}")
        lines.append("")

        damage_results = eng.get("damage_results", [])
        attacker_results = eng.get("attacker_results", [])
        for dr in damage_results + attacker_results:
            unit = dr.get("unit", {})
            name = unit.get("name", unit.get("_uid", "?"))
            party = unit.get("party", "")
            side_cn = "红方" if party == "red" else "蓝方"
            unit_type = unit.get("type", "infantry")
            type_cn = _UNIT_TYPE_NAMES.get(unit_type, unit_type)

            casualty = dr.get("casualty", 0)
            org_dmg = dr.get("organization_damage", 0)
            morale_dmg = dr.get("morale_damage", 0)
            new_org = dr.get("new_organization")
            new_morale = dr.get("new_morale")
            new_number = dr.get("new_number")
            new_status = dr.get("new_status", "")
            status_cn = _STATUS_NAMES.get(new_status, new_status)
            auth = unit.get("authorized_number")

            lines.append(f"**{side_cn} {name}**（{type_cn}）")
            lines.append(f"- 人员损失：{casualty} 人（当前 {new_number or '-'}/{auth or '-'}）")
            lines.append(f"- 组织度损伤：{org_dmg:.2%}（当前 {(new_org if new_org is not None else 0):.2%}）")
            lines.append(f"- 士气损伤：{morale_dmg:.2%}（当前 {(new_morale if new_morale is not None else 0):.2%}）")
            lines.append(f"- 状态：{status_cn}")
            lines.append("")

        new_fortress = eng.get("new_fortress_level")
        if new_fortress is not None and fortress > 0:
            lines.append(f"工事损伤后等级：{new_fortress:.2f}")
            lines.append("")

    return "\n".join(lines)


# 步兵和装甲部队：可战斗后立刻占据目标格
_OCCUPY_ON_CLEAR_TYPES = {"infantry", "tank", "mechanized_infantry"}

# 有效占领排除的状态（与 session 中一致）
_INVALID_OCCUPY_STATUS = {"retreating", "combat_incapable", "destroyed", "reorganizing"}

from wargame.commands import (
    _count_attack_directions,
    _get_unit_cell_id,
    _has_valid_retreat_path,
    _move_unit_to_cell,
)


class RefereeToolkit(Toolkit):
    """
    裁判工具集
    
    提供全局视角的战场信息查询和战斗结算功能
    """
    
    def __init__(self, api: WargameAPI):
        self.api = api
        tools = [
            self.get_battlefield_status,
            self.resolve_round_combat,
            self.update_scores,
            self.check_victory_condition,
            self.get_all_units_status,
            self.advance_to_next_round,
            self.get_unit_details,
            self.get_cell_details,
        ]
        super().__init__(name="referee_tools", tools=tools)
    
    def get_battlefield_status(self) -> str:
        """
        获取完整战场态势（全局视角）
        
        返回当前回合、得分、双方单位状态等信息的 JSON 格式摘要
        """
        summary = self.api.get_battlefield_summary()
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    def resolve_round_combat(self) -> str:
        """
        计算本回合所有交战的损伤结果
        
        遍历所有 attacking 状态的单位，计算对目标格子防御方的损伤，
        并应用损伤结果（更新 organization_level, morale 等）
        
        返回战斗结果摘要
        """
        session = self.api.session
        combat_results = []
        
        # 收集所有进攻中的单位
        attackers_by_target: Dict[str, List[Dict]] = {}
        
        for uid, unit in session._real_units.items():
            if unit.get("status") == "attacking":
                target_cell = unit.get("_attack_target")
                if target_cell:
                    if target_cell not in attackers_by_target:
                        attackers_by_target[target_cell] = []
                    attackers_by_target[target_cell].append(unit)
        
        # 对每个被攻击的格子进行战斗结算
        combat_participants: Set[str] = set()
        for target_cell, attackers in attackers_by_target.items():
            # 获取防御方单位
            defenders = []
            cell = session.cells.get(target_cell, {})
            cell_units = session._all_units_by_cell.get(target_cell, [])
            
            for u in cell_units:
                # 只有非进攻方的单位作为防御方
                if u not in attackers:
                    defenders.append(u)
            
            if not defenders:
                combat_results.append({
                    "target_cell": target_cell,
                    "attackers": [a.get("name", a.get("_uid")) for a in attackers],
                    "defenders": [],
                    "message": "目标格子没有防御方单位",
                    "damage_results": []
                })
                continue
            
            # 计算距离（使用第一个进攻方的位置）
            attacker_cell = _get_unit_cell_id(session, attackers[0].get("_uid"))
            if attacker_cell:
                from wargame.commands import _cell_distance
                grid_type = getattr(session, "grid_type", "hex")
                distance = _cell_distance(attacker_cell, target_cell, grid_type)
            else:
                distance = 1
            
            # 围攻机制：攻击路数、是否被包围
            attack_directions_count = _count_attack_directions(
                session, attackers, target_cell
            )
            first_defender = defenders[0] if defenders else None
            is_surrounded = (
                not _has_valid_retreat_path(session, first_defender, target_cell)
                if first_defender
                else False
            )
            
            # 构造地形信息
            cell_terrain = {
                "terrain": cell.get("terrain", "plain"),
                "fortress_level": cell.get("fortress_level", 0),
                "logistics_level": cell.get("logistics_level", 1.0),
            }
            
            # 调用损伤计算
            try:
                engagement = resolve_engagement(
                    attackers=attackers,
                    defenders=defenders,
                    cell_terrain=cell_terrain,
                    distance=distance,
                    attack_directions_count=attack_directions_count,
                    is_surrounded=is_surrounded,
                )
                damage_results = engagement.get("defender_results", [])
                attacker_results = engagement.get("attacker_results", [])

                # 应用防御方损伤
                for result in damage_results:
                    defender_id = result.get("defender_id")
                    defender = session._real_units.get(defender_id)
                    if defender:
                        # 更新组织度
                        org_damage = result.get("organization_damage", 0)
                        old_org = defender.get("organization_level", 1.0)
                        new_org = max(0, old_org - org_damage)
                        defender["organization_level"] = new_org
                        
                        # 更新士气
                        morale_damage = result.get("morale_damage", 0)
                        old_morale = defender.get("morale", 1.0)
                        new_morale = max(0, old_morale - morale_damage)
                        defender["morale"] = new_morale
                        
                        # 更新人员数量
                        casualty = result.get("casualty", 0)
                        old_number = defender.get("number", 100)
                        new_number = max(0, old_number - casualty)
                        defender["number"] = new_number
                        
                        # 检查是否丧失战斗力（尊重损伤模块的 suggested_status）
                        suggested = result.get("new_state", "")
                        if suggested == "destroyed" or new_org <= 0:
                            defender["status"] = "destroyed"
                        elif new_org <= 0.1:
                            defender["status"] = "combat_incapable"
                        elif new_morale <= 0.2 or suggested == "retreating":
                            defender["status"] = "retreating"
                            from wargame.commands import (
                                _get_retreat_target_for_cell,
                                _clear_command_state,
                            )
                            _clear_command_state(defender)
                            retreat_target = _get_retreat_target_for_cell(
                                session, target_cell, defender.get("party", "")
                            )
                            if retreat_target:
                                defender["_retreat_target"] = retreat_target
                        
                        # 被包围部队战败则直接消灭
                        if is_surrounded and defender["status"] in (
                            "retreating",
                            "combat_incapable",
                        ):
                            defender["status"] = "destroyed"
                        
                        result["applied"] = True
                        result["new_organization"] = new_org
                        result["new_morale"] = new_morale
                        result["new_number"] = new_number
                        result["new_status"] = defender.get("status")

                # 应用攻击方损伤（防御方反击）
                for result in attacker_results:
                    attacker_id = result.get("attacker_id")
                    attacker = session._real_units.get(attacker_id)
                    if attacker:
                        org_damage = result.get("organization_damage", 0)
                        old_org = attacker.get("organization_level", 1.0)
                        new_org = max(0, old_org - org_damage)
                        attacker["organization_level"] = new_org

                        morale_damage = result.get("morale_damage", 0)
                        old_morale = attacker.get("morale", 1.0)
                        new_morale = max(0, old_morale - morale_damage)
                        attacker["morale"] = new_morale

                        # 炮兵攻击时不受人员损失（远程火力不受反击伤亡）
                        casualty = 0 if attacker.get("type") == "artillery" else result.get("casualty", 0)
                        old_number = attacker.get("number", 100)
                        new_number = max(0, old_number - casualty)
                        attacker["number"] = new_number

                        if new_org <= 0:
                            attacker["status"] = "destroyed"
                        elif new_org <= 0.1:
                            attacker["status"] = "combat_incapable"
                        elif new_morale <= 0.2:
                            attacker["status"] = "retreating"
                            from wargame.commands import (
                                _get_retreat_target_for_cell,
                                _clear_command_state,
                            )
                            _clear_command_state(attacker)
                            attacker_cell = _get_unit_cell_id(session, attacker_id)
                            if attacker_cell:
                                retreat_target = _get_retreat_target_for_cell(
                                    session, attacker_cell, attacker.get("party", "")
                                )
                                if retreat_target:
                                    attacker["_retreat_target"] = retreat_target

                        result["applied"] = True
                        result["new_organization"] = new_org
                        result["new_morale"] = new_morale
                        result["new_number"] = new_number
                        result["new_status"] = attacker.get("status")

                # 战斗经验增长：进攻方 +0.04，防守方 +0.02
                for attacker in attackers:
                    uid = attacker.get("_uid")
                    if uid:
                        combat_participants.add(uid)
                        exp = float(attacker.get("experience", 0.5))
                        attacker["experience"] = min(1.0, exp + 0.04)
                for defender in defenders:
                    uid = defender.get("_uid")
                    if uid:
                        combat_participants.add(uid)
                        exp = float(defender.get("experience", 0.5))
                        defender["experience"] = min(1.0, exp + 0.02)

                # 应用工事损伤
                fortress_damage = damage_results[0].get("fortress_damage", 0) if damage_results else 0
                old_fortress = cell.get("fortress_level", 0)
                new_fortress = max(0.0, old_fortress - fortress_damage)
                cell["fortress_level"] = new_fortress

                # 步兵和装甲部队：若目标格内敌军全部被消灭或撤退，立刻占据目标格
                defenders_all_cleared = all(
                    d.get("status") in _INVALID_OCCUPY_STATUS for d in defenders
                )
                # 防守方战败时，所有防守方部队（含 combat_incapable）均撤退，
                # 优先撤退至有本方军队的相邻格，其次撤退至无敌方的格子
                if defenders_all_cleared:
                    from wargame.commands import (
                        _get_retreat_target_for_cell,
                        _clear_command_state,
                    )
                    for d in defenders:
                        if d.get("status") == "destroyed":
                            continue
                        if d.get("status") == "retreating":
                            continue
                        d["status"] = "retreating"
                        _clear_command_state(d)
                        retreat_target = _get_retreat_target_for_cell(
                            session, target_cell, d.get("party", ""), prefer_friendly=True
                        )
                        if retreat_target:
                            d["_retreat_target"] = retreat_target
                occupy_units = []
                if defenders_all_cleared:
                    for atk in attackers:
                        if atk.get("status") not in _INVALID_OCCUPY_STATUS:
                            if atk.get("type", "infantry") in _OCCUPY_ON_CLEAR_TYPES:
                                occupy_units.append(atk)

                for u in occupy_units:
                    from_cell = _get_unit_cell_id(session, u.get("_uid"))
                    if from_cell and from_cell != target_cell:
                        _move_unit_to_cell(session, u, from_cell, target_cell)
                        u.pop("_attack_target", None)
                        if u.get("status") == "attacking":
                            u["status"] = "ready_for_combat"

                # 目标格被攻占后，所有攻击该格的本方部队（含炮兵、无人机、电子战等）均变为准备战斗
                if defenders_all_cleared:
                    for atk in attackers:
                        if atk.get("status") not in _INVALID_OCCUPY_STATUS:
                            atk.pop("_attack_target", None)
                            if atk.get("status") == "attacking":
                                atk["status"] = "ready_for_combat"

                result_entry = {
                    "target_cell": target_cell,
                    "attackers": [a.get("name", a.get("_uid")) for a in attackers],
                    "defenders": [d.get("name", d.get("_uid")) for d in defenders],
                    "terrain": cell_terrain,
                    "distance": distance,
                    "attack_directions_count": attack_directions_count,
                    "is_surrounded": is_surrounded,
                    "damage_results": damage_results,
                    "attacker_results": attacker_results,
                    "fortress_damage": fortress_damage,
                    "new_fortress_level": new_fortress,
                }
                if occupy_units:
                    result_entry["occupy_units"] = [u.get("name", u.get("_uid")) for u in occupy_units]
                    result_entry["message"] = f"敌军已清除，{len(occupy_units)} 支步兵/装甲部队占据目标格"
                combat_results.append(result_entry)
                
            except Exception as e:
                combat_results.append({
                    "target_cell": target_cell,
                    "attackers": [a.get("name", a.get("_uid")) for a in attackers],
                    "defenders": [d.get("name", d.get("_uid")) for d in defenders],
                    "error": str(e)
                })
        
        # 更新情报视图
        if combat_results:
            # 记录战斗接触
            combat_info = {
                "round": session.current_round,
                "engagements": len(combat_results)
            }
            self.api.update_intel(combat_results=combat_info)
        
        # 记录本回合被攻击的格子，供 advance_round 补给与后勤逻辑使用
        attacked_cells = {r.get("target_cell") for r in combat_results if r.get("target_cell")}
        self.api.record_attacked_cells(attacked_cells)
        self.api.record_combat_participants(combat_participants)
        
        return json.dumps({
            "round": session.current_round,
            "total_engagements": len(combat_results),
            "results": combat_results
        }, ensure_ascii=False, indent=2)
    
    def update_scores(self) -> str:
        """
        更新得分并返回占领情况
        
        检查所有得分点的占领状态，更新进攻方得分
        """
        added_score = self.api.update_score_from_captured_points()
        
        score_points = self.api.get_score_points_config()
        captured = list(self.api.session.captured_score_points)
        
        return json.dumps({
            "current_round": self.api.get_current_round(),
            "score_added_this_round": added_score,
            "total_attacker_score": self.api.get_attacker_score(),
            "victory_threshold": self.api.session.victory_threshold,
            "score_points": {
                cid: {
                    "value": pts,
                    "captured": cid in captured
                }
                for cid, pts in score_points.items()
            }
        }, ensure_ascii=False, indent=2)
    
    def check_victory_condition(self) -> str:
        """
        检查胜负条件
        
        返回当前胜负状态：
        - ongoing: 推演继续
        - attacker_win: 进攻方胜利（达到得分阈值）
        - defender_win: 防御方胜利（回合耗尽）
        """
        status = self.api.check_victory()
        
        result = {
            "status": status,
            "current_round": self.api.get_current_round(),
            "max_rounds": self.api.get_max_rounds(),
            "attacker_score": self.api.get_attacker_score(),
            "victory_threshold": self.api.session.victory_threshold,
        }
        
        if status == "attacker_win":
            result["message"] = f"进攻方胜利！得分 {result['attacker_score']} 达到阈值 {result['victory_threshold']}"
        elif status == "defender_win":
            result["message"] = f"防御方胜利！进攻方在 {result['max_rounds']} 回合内未能达到得分阈值"
        else:
            result["message"] = f"推演继续，当前回合 {result['current_round'] + 1}/{result['max_rounds']}，得分 {result['attacker_score']}/{result['victory_threshold']}"
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def get_all_units_status(self) -> str:
        """
        获取所有单位的详细状态
        
        返回红蓝双方所有单位的信息
        """
        red_units = self.api.get_all_units(side="red")
        blue_units = self.api.get_all_units(side="blue")
        
        return json.dumps({
            "red_units": red_units,
            "blue_units": blue_units,
            "summary": {
                "red_total": len(red_units),
                "blue_total": len(blue_units),
            }
        }, ensure_ascii=False, indent=2)
    
    def advance_to_next_round(self) -> str:
        """
        推进到下一回合
        
        更新回合计数，重建单位索引
        """
        old_round = self.api.get_current_round()
        self.api.advance_round()
        new_round = self.api.get_current_round()
        
        return json.dumps({
            "old_round": old_round,
            "new_round": new_round,
            "message": f"已推进到第 {new_round + 1} 回合"
        }, ensure_ascii=False, indent=2)
    
    def get_unit_details(self, unit_id: str) -> str:
        """
        获取指定单位的详细信息（裁判可查看所有单位）
        
        Args:
            unit_id: 单位 ID 或名称
        """
        session = self.api.session
        unit = session._real_units.get(unit_id)
        
        if not unit:
            return json.dumps({
                "error": f"单位 {unit_id} 不存在"
            }, ensure_ascii=False)
        
        cell_id = _get_unit_cell_id(session, unit_id)
        
        return json.dumps({
            "id": unit_id,
            "name": unit.get("name", unit_id),
            "type": unit.get("type", "infantry"),
            "party": unit.get("party", ""),
            "status": unit.get("status", "ready_for_combat"),
            "cell_id": cell_id,
            "number": unit.get("number", 100),
            "morale": unit.get("morale", 0.5),
            "organization_level": unit.get("organization_level", 0.5),
            "experience": unit.get("experience", "veteran"),
            "supply_level": unit.get("supply_level", 1.0),
            "_march_target": unit.get("_march_target"),
            "_march_path": unit.get("_march_path"),
            "_march_path_index": unit.get("_march_path_index"),
            "_attack_target": unit.get("_attack_target"),
            "_retreat_target": unit.get("_retreat_target"),
            "_scout_targets": unit.get("_scout_targets"),
        }, ensure_ascii=False, indent=2)
    
    def get_cell_details(self, cell_id: str) -> str:
        """
        获取指定格子的详细信息
        
        Args:
            cell_id: 格子 ID（格式 "row,col"）
        """
        session = self.api.session
        cell = session.cells.get(cell_id)
        
        if not cell:
            return json.dumps({
                "error": f"格子 {cell_id} 不存在"
            }, ensure_ascii=False)
        
        # 获取格子中的单位
        units = session._all_units_by_cell.get(cell_id, [])
        
        return json.dumps({
            "cell_id": cell_id,
            "row": cell.get("row", 0),
            "col": cell.get("col", 0),
            "terrain": cell.get("terrain", "plain"),
            "fortress_level": cell.get("fortress_level", 0),
            "logistics_level": cell.get("logistics_level", 1.0),
            "score_point": cell.get("score_point", False),
            "score_value": cell.get("score_value", 0),
            "units": [
                {
                    "id": u.get("_uid"),
                    "name": u.get("name"),
                    "party": u.get("party"),
                    "type": u.get("type"),
                    "status": u.get("status"),
                }
                for u in units
            ]
        }, ensure_ascii=False, indent=2)
