"""
推演会话：回合、得分点、胜负
提供得分点配置、占领判定、得分结算、胜负检查等接口
"""

from typing import Any, Dict, List, Optional, Set, Tuple

from .intel import IntelView, get_cell_intel_level, get_unit_estimate, get_visible_units, update_intel

# 有效占领排除的状态
_INVALID_OCCUPY_STATUS = {"retreating", "combat_incapable", "destroyed", "reorganizing"}


def _cell_id(row: int, col: int) -> str:
    return f"{row},{col}"


def _flatten_grid(grid: List[List[Dict]]) -> Dict[str, Dict]:
    """将二维 grid 转为 cell_id -> cell 的映射，并设置 logistics_level_max"""
    out = {}
    for row_idx, row in enumerate(grid):
        for col_idx, cell in enumerate(row):
            cid = _cell_id(row_idx, col_idx)
            flat = {**cell, "row": row_idx, "col": col_idx}
            if "logistics_level_max" not in flat:
                flat["logistics_level_max"] = flat.get("logistics_level", 0.5)
            out[cid] = flat
    return out


class WargameSession:
    """
    推演会话，维护回合、得分、情报视图等状态
    可从 battlefield_data 初始化
    """

    def __init__(
        self,
        grid: List[List[Dict]],
        total_turns: int = 48,
        victory_score_threshold: int = 100,
        attacker_side: str = "red",
        defender_side: str = "blue",
        time_per_round: float = 1.0,
        grid_type: str = "square",
    ):
        self.grid = grid
        self.cells = _flatten_grid(grid)
        self.grid_type = grid_type  # "square" | "hex"
        self.total_turns = total_turns
        self.victory_threshold = victory_score_threshold
        self.attacker_side = attacker_side
        self.defender_side = defender_side
        self.time_per_round = time_per_round  # 每回合的时间（用于行军回合数计算）
        self.current_round = 0
        self.turn_weather: List[Dict[str, Any]] = []
        self.captured_score_points: Set[str] = set()
        self.attacker_score = 0
        self.views: Dict[str, IntelView] = {
            attacker_side: IntelView(attacker_side),
            defender_side: IntelView(defender_side),
        }
        self._all_units_by_cell: Dict[str, List[Dict]] = {}
        self._unit_ownership: Dict[str, str] = {}
        self._real_units: Dict[str, Dict] = {}
        self._rebuild_units()

    def _rebuild_units(self) -> None:
        self._all_units_by_cell = {}
        self._unit_ownership = {}
        self._real_units = {}
        for cid, cell in self.cells.items():
            units = cell.get("units", [])
            if units:
                self._all_units_by_cell[cid] = units
                for u in units:
                    uid = u.get("id") or u.get("name") or str(id(u))
                    u["_uid"] = uid
                    self._unit_ownership[uid] = u.get("party", "")
                    self._real_units[uid] = u
                    if "supplies" not in u and "supply" not in u:
                        u["supplies"] = 1000

    def advance_round(self) -> None:
        self.current_round += 1
        self._rebuild_units()

    def get_score_points_config(self) -> Dict[str, int]:
        """返回得分点配置 { cell_id: points_value }"""
        out = {}
        for cid, cell in self.cells.items():
            if cell.get("score_point") and cell.get("score_value", 0) > 0:
                out[cid] = int(cell["score_value"])
        return out

    def get_current_round(self) -> int:
        return self.current_round

    def get_max_rounds(self) -> int:
        return self.total_turns

    def get_attacker_score(self, side: Optional[str] = None) -> int:
        side = side or self.attacker_side
        if side == self.attacker_side:
            return self.attacker_score
        return 0

    def _has_valid_occupier(self, cell_id: str, side: str) -> bool:
        cell = self.cells.get(cell_id, {})
        units = cell.get("units", [])
        for u in units:
            if u.get("party") == side and u.get("status") not in _INVALID_OCCUPY_STATUS:
                return True
        return False

    def _has_enemy_occupier(self, cell_id: str, side: str) -> bool:
        cell = self.cells.get(cell_id, {})
        units = cell.get("units", [])
        defender = self.defender_side if side == self.attacker_side else self.attacker_side
        for u in units:
            if u.get("party") == defender and u.get("status") not in _INVALID_OCCUPY_STATUS:
                return True
        return False

    def is_cell_occupied_by_side(self, cell_id: str, side: str) -> bool:
        """判断某格是否被某阵营有效占领"""
        return self._has_valid_occupier(cell_id, side)

    def update_score_from_captured_points(self, round_num: Optional[int] = None) -> int:
        """回合结束时根据占领情况更新进攻方得分，返回本回合新增得分"""
        round_num = round_num if round_num is not None else self.current_round
        added = 0
        config = self.get_score_points_config()
        for cid, pts in config.items():
            if cid in self.captured_score_points:
                continue
            if self._has_valid_occupier(cid, self.attacker_side):
                if not self._has_enemy_occupier(cid, self.attacker_side):
                    self.captured_score_points.add(cid)
                    self.attacker_score += pts
                    added += pts
        return added

    def check_victory(self, round_num: Optional[int] = None) -> str:
        """
        返回胜负结果: "attacker_win" | "defender_win" | "ongoing"
        current_round 为 0 表示第 1 回合，完成 total_turns 回合后（current_round == total_turns-1 时）防御方胜
        """
        r = round_num if round_num is not None else self.current_round
        if self.attacker_score >= self.victory_threshold:
            return "attacker_win"
        # 已完成 total_turns 回合时结束（current_round 从 0 起，完成第 N 回合时 current_round=N-1）
        if r >= self.total_turns - 1:
            return "defender_win"
        return "ongoing"

    def get_visible_units(self, side: str) -> Dict[str, Any]:
        return get_visible_units(
            side,
            self.current_round,
            self.grid,
            self.views,
            self._all_units_by_cell,
            self._unit_ownership,
            cells=self.cells,
            grid_type=self.grid_type,
        )

    def get_unit_estimate(self, side: str, unit_id: str) -> Optional[Dict[str, Any]]:
        return get_unit_estimate(
            side, unit_id, self._real_units, self._unit_ownership, self.views
        )

    def get_cell_intel_level(self, side: str, cell_id: str) -> str:
        return get_cell_intel_level(side, cell_id, self.views)

    def update_intel_view(
        self,
        recon_results: Optional[Dict[str, Set[str]]] = None,
        combat_results: Optional[Dict[str, Any]] = None,
    ) -> None:
        update_intel(
            self.views,
            recon_results=recon_results,
            combat_results=combat_results,
            round_num=self.current_round,
        )


def _sanitize_unit_for_export(unit: Dict[str, Any]) -> Dict[str, Any]:
    """移除单位内部字段（_ 开头），保留与 battlefield_data 一致的字段"""
    return {k: v for k, v in unit.items() if not k.startswith("_")}


def export_battlefield_state(
    battlefield_meta: Dict[str, Any], session: WargameSession
) -> Dict[str, Any]:
    """
    将会话当前状态导出为与 battlefield_data.json 结构一致的字典。

    Args:
        battlefield_meta: 原始战场元数据（含 width, height, turn_weather 等）
        session: 当前推演会话

    Returns:
        可序列化为 JSON 的战场状态字典
    """
    # 使用 session.cells（含 fortress_level 等运行时更新）而非 grid，保证与玩家视角一致
    grid_export = []
    for row_idx, row in enumerate(session.grid):
        row_export = []
        for col_idx, cell in enumerate(row):
            cid = _cell_id(row_idx, col_idx)
            live_cell = session.cells.get(cid, cell)
            cell_copy = dict(live_cell)
            units = cell_copy.get("units", [])
            cell_copy["units"] = [_sanitize_unit_for_export(u) for u in units]
            row_export.append(cell_copy)
        grid_export.append(row_export)

    out = {
        "width": battlefield_meta.get("width"),
        "height": battlefield_meta.get("height"),
        "game_start": battlefield_meta.get("game_start"),
        "turn_time": battlefield_meta.get("turn_time"),
        "total_turns": battlefield_meta.get("total_turns"),
        "attacker_win_score_threshold": battlefield_meta.get("attacker_win_score_threshold"),
        "turn_weather": battlefield_meta.get("turn_weather"),
        "grid": grid_export,
        "current_round": session.current_round,
        "attacker_score": session.attacker_score,
        "captured_score_points": list(session.captured_score_points),
    }
    if battlefield_meta.get("grid_type"):
        out["grid_type"] = battlefield_meta["grid_type"]
    return out


def create_session_from_battlefield(battlefield: Dict[str, Any]) -> WargameSession:
    """从 battlefield_data.json 结构创建会话"""
    grid = battlefield.get("grid", [])
    total = battlefield.get("total_turns", 48)
    threshold = battlefield.get("attacker_win_score_threshold", 100)
    turn_time = battlefield.get("turn_time", {})
    time_per_round = float(turn_time.get("value", 1)) if isinstance(turn_time, dict) else 1.0
    grid_type = battlefield.get("grid_type", "hex")
    turn_weather = battlefield.get("turn_weather", [])
    session = WargameSession(
        grid=grid,
        total_turns=total,
        victory_score_threshold=threshold,
        attacker_side="red",
        defender_side="blue",
        time_per_round=time_per_round,
        grid_type=grid_type,
    )
    session.turn_weather = turn_weather
    return session


def create_session_from_saved_state(
    saved_state: Dict[str, Any],
    battlefield_meta: Dict[str, Any],
) -> WargameSession:
    """
    从保存的推演状态恢复会话。
    saved_state 来自 export_battlefield_state 输出；
    battlefield_meta 为原始战场元数据（含 turn_weather、grid_type 等）。
    """
    merged = dict(battlefield_meta)
    merged["grid"] = saved_state.get("grid", merged.get("grid", []))
    merged["total_turns"] = saved_state.get("total_turns", merged.get("total_turns", 48))
    merged["attacker_win_score_threshold"] = merged.get(
        "attacker_win_score_threshold", 100
    )
    session = create_session_from_battlefield(merged)
    session.current_round = int(saved_state.get("current_round", 0))
    session.attacker_score = int(saved_state.get("attacker_score", 0))
    session.captured_score_points = set(
        saved_state.get("captured_score_points", [])
    )
    return session
