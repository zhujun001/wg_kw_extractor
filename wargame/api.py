"""
兵棋推演沙盘 — 第十一节完整 Python API
供智能体与裁判调用的统一接口
包含：损伤计算、战场迷雾与情报、得分点与回合制胜负
"""

from typing import Any, Dict, List, Optional, Set, Union

from .commands import (
    CommandResult,
    execute_command as _execute_command_impl,
    COMMAND_MAP,
    _get_adjacent_cell_ids,
    _get_unit_cell_id,
    _cell_distance,
    _get_unit_combat_radius,
    _is_adjacent,
    apply_march_progress,
    apply_reorganize_progress,
    apply_retreat_progress,
)
from .supply import (
    apply_logistics_level_update,
    apply_org_morale_recovery,
    apply_supply_consumption,
    apply_supply_replenishment,
    apply_supply_zero_decay,
    check_auto_retreat,
)
from .damage import (
    apply_damage,
    compute_actual_damage,
    get_base_damage as _get_base_damage_impl,
    get_quality_modifier,
    get_status_modifier,
    get_terrain_fort_modifier,
    resolve_engagement as _resolve_engagement_impl,
)
from .intel import (
    INTEL_APPROX_AREA,
    INTEL_ESTIMATE,
    INTEL_PRECISE,
    INTEL_SPECULATION,
    INTEL_UNKNOWN,
    get_cell_intel_level as _get_cell_intel_level_impl,
    get_unit_estimate as _get_unit_estimate_impl,
    get_visible_units as _get_visible_units_impl,
    update_intel as _update_intel_impl,
)
from .session import WargameSession, create_session_from_battlefield
from .unit_stats import get_unit_base_stats


# =============================================================================
# 一、损伤计算（底层用真实数据，可独立调用）
# =============================================================================


def get_base_damage(
    attacker_type: str,
    target_type: str,
    distance: float = 0,
    fire_power: float = 1.0,
    *,
    attack_value: Optional[float] = None,
    defense_value: Optional[float] = None,
) -> float:
    """
    返回基础损伤（0~1）。
    fire_power 为火力强度系数 [0,1]，默认 1.0。
    """
    base = _get_base_damage_impl(
        attacker_type, target_type, distance,
        attack_value=attack_value,
        defense_value=defense_value,
    )
    return min(1.0, max(0, base * max(0, min(1, fire_power))))


# 以下直接重导出，保持设计文档签名
get_terrain_fort_modifier = get_terrain_fort_modifier  # noqa: F811
get_quality_modifier = get_quality_modifier  # noqa: F811
get_status_modifier = get_status_modifier  # noqa: F811
compute_actual_damage = compute_actual_damage
apply_damage = apply_damage


def resolve_engagement(
    attackers: List[Dict[str, Any]],
    defenders: List[Dict[str, Any]],
    cell_terrain: Dict[str, Any],
    distance: float = 0,
    *,
    attack_directions_count: int = 1,
    is_surrounded: bool = False,
) -> Dict[str, Any]:
    """
    计算一次「攻击方列表 → 防御方列表」的打击及防御方反击。
    cell_terrain 可为完整格子 dict（含 terrain, fortress_level, logistics_level 等）。
    返回 {"defender_results": [...], "attacker_results": [...]}，
    分别包含防御方与攻击方受到的损伤及状态变化。

    attack_directions_count: 攻击路数，多路围攻时增加损伤
    is_surrounded: 是否被包围，被包围时增加士气损伤
    """
    return _resolve_engagement_impl(
        attackers,
        defenders,
        cell_terrain,
        distance,
        attack_directions_count=attack_directions_count,
        is_surrounded=is_surrounded,
    )


# =============================================================================
# 二、战场迷雾与情报（需会话上下文）
# =============================================================================


class WargameAPI:
    """
    推演 API 门面，封装损伤、情报、得分、胜负接口。
    供智能体与裁判统一调用。
    """

    def __init__(self, session: WargameSession):
        self._session = session
        self._attacked_cells: Set[str] = set()
        self._combat_participants: Set[str] = set()

    def record_attacked_cells(self, cells: Set[str]) -> None:
        """记录本回合被攻击的格子，供 advance_round 补给与后勤逻辑使用"""
        self._attacked_cells = set(cells)

    def record_combat_participants(self, uids: Set[str]) -> None:
        """记录本回合参战单位，供 advance_round 组织度士气恢复逻辑使用（参战单位不恢复）"""
        self._combat_participants = set(uids)

    # --- 情报接口 ---

    def get_visible_units(
        self, side: str, round_num: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        返回某阵营当前可见的己方与敌方单位列表。
        己方在交战中/撤退中的单位可返回「估计」结构。
        """
        r = round_num if round_num is not None else self._session.current_round
        return _get_visible_units_impl(
            side,
            r,
            self._session.grid,
            self._session.views,
            self._session._all_units_by_cell,
            self._session._unit_ownership,
            cells=self._session.cells,
            grid_type=self._session.grid_type,
        )

    def get_unit_estimate(
        self, side: str, unit_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        返回某阵营对该 unit 的情报。
        若为己方且非交战/撤退则返回真实或近似真实；否则返回估计（可能为 None 表示完全未知）。
        """
        return _get_unit_estimate_impl(
            side,
            unit_id,
            self._session._real_units,
            self._session._unit_ownership,
            self._session.views,
        )

    def update_intel(
        self,
        recon_results: Optional[Dict[str, Set[str]]] = None,
        combat_results: Optional[Dict[str, Any]] = None,
        round_num: Optional[int] = None,
    ) -> None:
        """
        根据本回合侦察结果与战斗接触结果，更新各阵营情报视图。
        在回合结算时调用。
        """
        r = round_num if round_num is not None else self._session.current_round
        _update_intel_impl(
            self._session.views,
            recon_results=recon_results,
            combat_results=combat_results,
            round_num=r,
        )

    def get_cell_intel_level(self, side: str, cell_id: str) -> str:
        """
        返回某阵营对某格的情报等级。
        用于决策是否可对该格实施精确打击或需先侦察。
        """
        return _get_cell_intel_level_impl(side, cell_id, self._session.views)

    # --- 得分点、回合与胜负 ---

    def get_score_points_config(self) -> Dict[str, int]:
        """返回得分点配置 { cell_id: points_value }"""
        return self._session.get_score_points_config()

    def get_weather(self) -> Dict[str, Any]:
        """
        返回天气信息，供参谋制定计划使用。
        包含：当前回合天气、未来 3 回合天气预报。
        """
        turn_weather = getattr(self._session, "turn_weather", []) or []
        current = self._session.current_round
        weather_current = (
            turn_weather[current] if current < len(turn_weather) else {"weather": "clear", "wind_level": 0}
        )
        weather_forecast = []
        for i in range(1, 4):
            idx = current + i
            w = turn_weather[idx] if idx < len(turn_weather) else {"weather": "clear", "wind_level": 0}
            weather_forecast.append({"round": idx, **w})

        return {
            "weather_current": {"round": current, **weather_current},
            "weather_forecast_next_3": weather_forecast,
        }

    def get_current_round(self) -> int:
        """返回当前回合号"""
        return self._session.get_current_round()

    def get_max_rounds(self) -> int:
        """返回总回合数上限"""
        return self._session.get_max_rounds()

    def get_attacker_score(self, side: Optional[str] = None) -> int:
        """返回指定阵营（进攻方）当前累计胜利得分"""
        return self._session.get_attacker_score(side)

    def is_cell_occupied_by_side(self, cell_id: str, side: str) -> bool:
        """判断某格是否被某阵营有效占领（用于攻占判定）"""
        return self._session.is_cell_occupied_by_side(cell_id, side)

    def update_score_from_captured_points(
        self, round_num: Optional[int] = None
    ) -> int:
        """
        在回合结束时根据当前占领情况更新进攻方得分。
        仅对未计过分的新攻占得分点累加。返回本回合新增得分。
        """
        return self._session.update_score_from_captured_points(round_num)

    def check_victory(self, round_num: Optional[int] = None) -> str:
        """
        返回胜负结果：进攻方胜 / 防御方胜 / 未结束。
        返回值: "attacker_win" | "defender_win" | "ongoing"
        """
        return self._session.check_victory(round_num)

    def advance_round(self) -> None:
        """推进到下一回合：补给消耗与补充、后勤等级、自动撤退、单位衰减、行军/撤退、组织度士气恢复，再推进回合。"""
        attacked = self._attacked_cells
        apply_supply_replenishment(self._session, attacked)
        apply_supply_consumption(self._session, attacked)
        apply_logistics_level_update(self._session, attacked)
        check_auto_retreat(self._session, attacked)
        apply_supply_zero_decay(self._session)
        apply_march_progress(self._session)
        apply_retreat_progress(self._session)
        apply_reorganize_progress(self._session)
        apply_org_morale_recovery(self._session, self._combat_participants)
        self._session.advance_round()
        self._attacked_cells = set()
        self._combat_participants = set()

    @property
    def session(self) -> WargameSession:
        """获取底层会话对象"""
        return self._session

    # --- 指令接口 ---

    def execute_command(
        self,
        side: str,
        command_type: str,
        unit_id: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        统一指令执行入口
        
        Args:
            side: 阵营 ("red" 或 "blue")
            command_type: 指令类型 (standby, defend, fortify, march, attack, reorganize, retreat, scout)
            unit_id: 单位 ID
            **kwargs: 指令特定参数（如 target_cell, target_cells）
        
        Returns:
            指令执行结果字典，包含 success, message, unit_id, old_status, new_status, effects
        """
        result = _execute_command_impl(self._session, side, command_type, unit_id, **kwargs)
        return result.to_dict()

    def get_available_commands(self) -> List[str]:
        """返回所有可用的指令类型"""
        return list(COMMAND_MAP.keys())

    # --- 战场查询接口 ---

    def get_unit_info(
        self, side: str, unit_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        获取单位详细信息（考虑战场迷雾）
        
        对于己方单位返回完整信息，对于敌方单位返回估计信息
        
        Args:
            side: 请求方阵营
            unit_id: 单位 ID
            
        Returns:
            单位信息字典，或 None（未知单位）
        """
        # 检查是否为己方单位
        unit = self._session._real_units.get(unit_id)
        if not unit:
            return None
        
        unit_side = unit.get("party", "")
        
        if unit_side == side:
            # 己方单位，返回完整信息
            cell_id = _get_unit_cell_id(self._session, unit_id)
            return {
                "id": unit_id,
                "name": unit.get("name", unit_id),
                "type": unit.get("type", "infantry"),
                "party": unit_side,
                "status": unit.get("status", "ready_for_combat"),
                "cell_id": cell_id,
                "number": unit.get("number", 100),
                "morale": unit.get("morale", 0.5),
                "organization_level": unit.get("organization_level", 0.5),
                "experience": unit.get("experience", "veteran"),
                "supply_level": unit.get("supply_level", 1.0),
                "supplies": unit.get("supplies", unit.get("supply", 1000)),
                # 目标信息（如果有）
                "_march_target": unit.get("_march_target"),
                "_attack_target": unit.get("_attack_target"),
                "_retreat_target": unit.get("_retreat_target"),
                "_scout_targets": unit.get("_scout_targets"),
            }
        else:
            # 敌方单位，返回估计信息（通过情报系统）
            return self.get_unit_estimate(side, unit_id)

    def get_cell_info(
        self, side: str, cell_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        获取目标格子及其邻近格子信息（地形、工事、占领情况等）
        
        Args:
            side: 请求方阵营
            cell_id: 格子 ID（格式 "row,col"）
            
        Returns:
            格子信息字典，或 None（格子不存在）
        """
        cell = self._session.cells.get(cell_id)
        if not cell:
            return None
        
        # 基础地形信息（对所有人可见）
        info = {
            "cell_id": cell_id,
            "row": cell.get("row", 0),
            "col": cell.get("col", 0),
            "terrain": cell.get("terrain", "plain"),
            "fortress_level": cell.get("fortress_level", 0),
            "logistics_level": cell.get("logistics_level", 1.0),
            "score_point": cell.get("score_point", False),
            "score_value": cell.get("score_value", 0),
        }
        
        # 情报等级
        intel_level = self.get_cell_intel_level(side, cell_id)
        info["intel_level"] = intel_level
        
        # 占领情况
        info["occupied_by_own"] = self._session._has_valid_occupier(cell_id, side)
        enemy_side = (
            self._session.defender_side 
            if side == self._session.attacker_side 
            else self._session.attacker_side
        )
        info["occupied_by_enemy"] = self._session._has_valid_occupier(cell_id, enemy_side)
        
        # 本格的单位列表（考虑迷雾）
        visible = self.get_visible_units(side)
        own_units = [
            u for u in visible.get("own", [])
            if _get_unit_cell_id(self._session, u.get("_uid") or u.get("name")) == cell_id
        ]
        enemy_units = [
            u for u in visible.get("enemy", [])
            if u.get("cell_id") == cell_id
        ]
        
        info["own_units"] = own_units
        info["enemy_units"] = enemy_units

        # 邻近格子信息（复用 visible 避免重复调用）
        adj_ids = _get_adjacent_cell_ids(cell_id, self._session)
        neighbor_cells = []
        for nid in sorted(adj_ids):
            nc = self._session.cells.get(nid)
            if not nc:
                continue
            n_own = self._session._has_valid_occupier(nid, side)
            n_enemy = self._session._has_valid_occupier(nid, enemy_side)
            n_own_units = [
                u for u in visible.get("own", [])
                if _get_unit_cell_id(self._session, u.get("_uid") or u.get("name")) == nid
            ]
            n_enemy_units = [
                u for u in visible.get("enemy", [])
                if u.get("cell_id") == nid
            ]
            neighbor_cells.append({
                "cell_id": nid,
                "row": nc.get("row", 0),
                "col": nc.get("col", 0),
                "terrain": nc.get("terrain", "plain"),
                "fortress_level": nc.get("fortress_level", 0),
                "logistics_level": nc.get("logistics_level", 1.0),
                "score_point": nc.get("score_point", False),
                "score_value": nc.get("score_value", 0),
                "occupied_by_own": n_own,
                "occupied_by_enemy": n_enemy,
                "own_units": n_own_units,
                "enemy_units": n_enemy_units,
            })
        info["neighbor_cells"] = neighbor_cells

        return info

    def get_reachable_cells(
        self, side: str, unit_id: str, max_distance: Optional[int] = None
    ) -> List[str]:
        """
        获取单位可达格子列表（考虑行军速度）
        
        Args:
            side: 请求方阵营
            unit_id: 单位 ID
            max_distance: 最大距离限制（不指定则使用单位行军速度）
            
        Returns:
            可达格子 ID 列表
        """
        unit = self._session._real_units.get(unit_id)
        if not unit or unit.get("party") != side:
            return []
        
        current_cell = _get_unit_cell_id(self._session, unit_id)
        if not current_cell:
            return []
        
        # 获取行军速度（格数/回合），从 unit_type_base_stats 读取
        unit_type = unit.get("type", "infantry")
        stats = get_unit_base_stats(unit_type)
        speed = float(stats.get("march_speed", 2))
        
        if max_distance is not None:
            speed = min(speed, max_distance)
        
        # 找出所有在行军范围内的格子
        # 仅排除「己方可见的敌方占据格」，不可见的敌方格仍视为可达，避免战场迷雾泄露
        reachable = []
        visible = self.get_visible_units(side)
        cells_with_visible_enemy = {
            u.get("cell_id") for u in visible.get("enemy", [])
            if u.get("cell_id")
        }
        
        grid_type = getattr(self._session, "grid_type", "hex")
        for cid in self._session.cells.keys():
            if cid == current_cell:
                continue
            
            distance = _cell_distance(current_cell, cid, grid_type)
            if distance <= speed:
                # 仅当己方已知该格有敌方单位时才排除
                if cid not in cells_with_visible_enemy:
                    reachable.append(cid)
        
        return reachable

    def get_attackable_cells(
        self, side: str, unit_id: str
    ) -> List[str]:
        """
        获取单位可攻击格子列表（考虑射程）
        
        Args:
            side: 请求方阵营
            unit_id: 单位 ID
            
        Returns:
            可攻击格子 ID 列表
        """
        unit = self._session._real_units.get(unit_id)
        if not unit or unit.get("party") != side:
            return []
        
        current_cell = _get_unit_cell_id(self._session, unit_id)
        if not current_cell:
            return []
        
        # 获取作战半径
        combat_radius = _get_unit_combat_radius(unit)
        
        # 找出所有在攻击范围内的格子
        # 仅显示己方可见的敌方占据格，避免战场迷雾泄露
        attackable = []
        visible = self.get_visible_units(side)
        cells_with_visible_enemy = {
            u.get("cell_id") for u in visible.get("enemy", [])
            if u.get("cell_id")
        }
        
        grid_type = getattr(self._session, "grid_type", "hex")
        for cid in self._session.cells.keys():
            if cid == current_cell:
                continue
            
            distance = _cell_distance(current_cell, cid, grid_type)
            if distance <= combat_radius:
                # 仅当己方已知该格有敌方单位时才可攻击
                if cid in cells_with_visible_enemy:
                    attackable.append(cid)
        
        return attackable

    def get_scoutable_cells(self, side: str, unit_id: str) -> List[str]:
        """
        获取单位可侦察目标格子列表。
        无人机：作战半径内所有格子；非无人机：仅相邻格子。
        """
        unit = self._session._real_units.get(unit_id)
        if not unit or unit.get("party") != side:
            return []
        current_cell = _get_unit_cell_id(self._session, unit_id)
        if not current_cell:
            return []
        unit_type = unit.get("type", "infantry")
        is_drone = unit_type == "drone"
        grid_type = getattr(self._session, "grid_type", "hex")
        if is_drone:
            combat_radius = _get_unit_combat_radius(unit)
            scoutable = []
            for cid in self._session.cells.keys():
                if cid == current_cell:
                    continue
                if _cell_distance(current_cell, cid, grid_type) <= combat_radius:
                    scoutable.append(cid)
            return scoutable
        return _get_adjacent_cell_ids(current_cell, self._session)

    def get_all_units(self, side: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取所有单位（裁判接口，全局视角）
        
        Args:
            side: 如果指定，只返回该阵营的单位；否则返回所有单位
            
        Returns:
            单位列表
        """
        units = []
        for uid, unit in self._session._real_units.items():
            if side and unit.get("party") != side:
                continue
            
            cell_id = _get_unit_cell_id(self._session, uid)
            units.append({
                "id": uid,
                "name": unit.get("name", uid),
                "type": unit.get("type", "infantry"),
                "party": unit.get("party", ""),
                "status": unit.get("status", "ready_for_combat"),
                "cell_id": cell_id,
                "number": unit.get("number", 100),
                "authorized_number": unit.get("authorized_number"),
                "morale": unit.get("morale", 0.5),
                "organization_level": unit.get("organization_level", 0.5),
                "experience": unit.get("experience", "veteran"),
                "supply_level": unit.get("supply_level", 1.0),
                "supplies": unit.get("supplies", unit.get("supply", 1000)),
            })
        
        return units

    def get_my_units(self, side: str) -> List[Dict[str, Any]]:
        """
        获取己方所有单位（参谋接口）
        
        Args:
            side: 阵营
            
        Returns:
            己方单位列表
        """
        return self.get_all_units(side=side)

    def get_battlefield_summary(self) -> Dict[str, Any]:
        """
        获取战场态势摘要（裁判接口）
        
        Returns:
            包含回合、得分、双方单位数量等信息的摘要
        """
        red_units = self.get_all_units(side="red")
        blue_units = self.get_all_units(side="blue")
        
        # 统计各状态单位数量
        def count_by_status(units):
            counts = {}
            for u in units:
                status = u.get("status", "unknown")
                counts[status] = counts.get(status, 0) + 1
            return counts
        
        score_points = self.get_score_points_config()
        captured = list(self._session.captured_score_points)
        
        return {
            "current_round": self.get_current_round(),
            "max_rounds": self.get_max_rounds(),
            "attacker_score": self.get_attacker_score(),
            "victory_threshold": self._session.victory_threshold,
            "victory_status": self.check_victory(),
            "red_units": {
                "total": len(red_units),
                "by_status": count_by_status(red_units),
            },
            "blue_units": {
                "total": len(blue_units),
                "by_status": count_by_status(blue_units),
            },
            "score_points": {
                "total": len(score_points),
                "captured": len(captured),
                "captured_ids": captured,
                "config": score_points,
            },
        }


# =============================================================================
# 模块级便捷函数（需传入 session，供无 API 实例时调用）
# =============================================================================


def get_visible_units(
    session: WargameSession, side: str, round_num: Optional[int] = None
) -> Dict[str, Any]:
    """返回某阵营当前可见的己方与敌方单位列表"""
    r = round_num if round_num is not None else session.current_round
    return _get_visible_units_impl(
        side, r, session.grid, session.views,
        session._all_units_by_cell, session._unit_ownership,
        cells=session.cells,
        grid_type=session.grid_type,
    )


def get_unit_estimate(
    session: WargameSession, side: str, unit_id: str
) -> Optional[Dict[str, Any]]:
    """返回某阵营对该 unit 的情报"""
    return _get_unit_estimate_impl(
        side, unit_id, session._real_units,
        session._unit_ownership, session.views,
    )


def update_intel(
    session: WargameSession,
    recon_results: Optional[Dict[str, Set[str]]] = None,
    combat_results: Optional[Dict[str, Any]] = None,
    round_num: Optional[int] = None,
) -> None:
    """根据本回合侦察与战斗接触更新各阵营情报视图"""
    r = round_num if round_num is not None else session.current_round
    _update_intel_impl(
        session.views,
        recon_results=recon_results,
        combat_results=combat_results,
        round_num=r,
    )


def get_cell_intel_level(
    session: WargameSession, side: str, cell_id: str
) -> str:
    """返回某阵营对某格的情报等级"""
    return _get_cell_intel_level_impl(side, cell_id, session.views)


def get_score_points_config(session: WargameSession) -> Dict[str, int]:
    """返回得分点配置"""
    return session.get_score_points_config()


def get_current_round(session: WargameSession) -> int:
    """返回当前回合号"""
    return session.get_current_round()


def get_max_rounds(session: WargameSession) -> int:
    """返回总回合数上限"""
    return session.get_max_rounds()


def get_attacker_score(session: WargameSession, side: Optional[str] = None) -> int:
    """返回指定阵营（进攻方）当前累计胜利得分"""
    return session.get_attacker_score(side)


def is_cell_occupied_by_side(
    session: WargameSession, cell_id: str, side: str
) -> bool:
    """判断某格是否被某阵营有效占领"""
    return session.is_cell_occupied_by_side(cell_id, side)


def update_score_from_captured_points(
    session: WargameSession, round_num: Optional[int] = None
) -> int:
    """在回合结束时更新进攻方得分，返回本回合新增得分"""
    return session.update_score_from_captured_points(round_num)


def check_victory(session: WargameSession, round_num: Optional[int] = None) -> str:
    """返回胜负结果：attacker_win / defender_win / ongoing"""
    return session.check_victory(round_num)


__all__ = [
    # 会话与 API
    "WargameSession",
    "WargameAPI",
    "create_session_from_battlefield",
    # 指令相关
    "CommandResult",
    "COMMAND_MAP",
    # 损伤计算（独立）
    "get_base_damage",
    "get_terrain_fort_modifier",
    "get_quality_modifier",
    "get_status_modifier",
    "compute_actual_damage",
    "apply_damage",
    "resolve_engagement",
    # 情报（需 session）
    "get_visible_units",
    "get_unit_estimate",
    "update_intel",
    "get_cell_intel_level",
    # 得分与胜负（需 session）
    "get_score_points_config",
    "get_current_round",
    "get_max_rounds",
    "get_attacker_score",
    "is_cell_occupied_by_side",
    "update_score_from_captured_points",
    "check_victory",
    # 情报等级常量
    "INTEL_UNKNOWN",
    "INTEL_SPECULATION",
    "INTEL_APPROX_AREA",
    "INTEL_ESTIMATE",
    "INTEL_PRECISE",
]
