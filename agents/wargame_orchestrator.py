"""
兵棋推演编排器
协调裁判和双方参谋的交互，管理推演流程
支持人类 vs 人类、人类 vs AI、AI vs AI 三种模式
"""

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from wargame.api import WargameAPI
from wargame.session import (
    create_session_from_battlefield,
    create_session_from_saved_state,
    export_battlefield_state,
)
from .referee_agent import create_referee_agent


def _clear_stale_attack_targets(api: WargameAPI, side: str, orders: List[Dict[str, Any]]) -> None:
    """
    仅清除「本次提交中收到了非攻击指令」的单位的 _attack_target。
    未收到任何指令的单位若正在攻击，保留其攻击目标，箭头继续显示。
    """
    units_with_non_attack_order = {
        o["unit_id"] for o in orders
        if o.get("command_type") and o.get("command_type") != "attack"
    }

    def _unit_matches(u: Dict, oid: str) -> bool:
        return u.get("_uid") == oid or u.get("id") == oid or u.get("name") == oid

    for unit in api.session._real_units.values():
        if unit.get("party") != side:
            continue
        if not unit.get("_attack_target"):
            continue
        if any(_unit_matches(unit, oid) for oid in units_with_non_attack_order):
            unit.pop("_attack_target", None)
from .red_staff_agent import create_red_staff_agent
from .blue_staff_agent import create_blue_staff_agent
from .order_summary_agent import summarize_orders


class WargameOrchestrator:
    """
    兵棋推演编排器
    
    负责：
    - 加载战场数据并初始化会话
    - 创建裁判和双方参谋智能体
    - 协调每回合的推演流程
    - 记录推演历史
    - 支持 red_mode/blue_mode：human 或 ai
    """
    
    def __init__(
        self,
        battlefield_path: Optional[str] = None,
        battlefield: Optional[Dict[str, Any]] = None,
        model_id: str = "deepseek-chat",
        verbose: bool = True,
        state_dir: Optional[str] = None,
        red_mode: str = "ai",
        blue_mode: str = "ai",
    ):
        """
        初始化推演编排器
        
        Args:
            battlefield_path: 战场数据文件路径（JSON 格式），与 battlefield 二选一
            battlefield: 战场数据字典，与 battlefield_path 二选一
            model_id: 模型 ID（默认 deepseek-chat），base_url 和 api_key 从环境变量读取
            verbose: 是否输出详细日志
            state_dir: 回合状态 JSON 输出目录，为 None 时禁用导出
            red_mode: "human" 或 "ai"
            blue_mode: "human" 或 "ai"
        """
        self.verbose = verbose
        self.model_id = model_id
        self.state_dir = state_dir
        self.red_mode = red_mode if red_mode in ("human", "ai") else "ai"
        self.blue_mode = blue_mode if blue_mode in ("human", "ai") else "ai"
        
        # 加载战场数据
        if battlefield is not None:
            self._battlefield_meta = battlefield
        elif battlefield_path:
            battlefield_path = Path(battlefield_path)
            if not battlefield_path.exists():
                raise FileNotFoundError(f"战场数据文件不存在: {battlefield_path}")
            with open(battlefield_path, encoding="utf-8") as f:
                self._battlefield_meta = json.load(f)
        else:
            raise ValueError("必须提供 battlefield_path 或 battlefield")
        
        # 创建会话和 API
        session = create_session_from_battlefield(self._battlefield_meta)
        self.api = WargameAPI(session)
        
        # 创建三个智能体（共享同一个 API 实例）
        self.referee = create_referee_agent(self.api, model_id)
        self.red_staff = create_red_staff_agent(self.api, model_id)
        self.blue_staff = create_blue_staff_agent(self.api, model_id)
        
        # 推演历史记录
        self.history: List[Dict[str, Any]] = []
        
        # 本局推演的 session_id，供红蓝参谋 memory 跨回合保持
        self._wargame_session_id = str(uuid.uuid4())
        
        # 分段执行状态
        self._phase = "awaiting_red"
        self._current_round_num = 1
        self._red_orders_done = False
        self._blue_orders_done = False
        self._ai_lock = threading.Lock()
        self._round_start_action_snapshot: Optional[Dict[str, Dict[str, Any]]] = None
        self._take_round_start_action_snapshot()

        if self.verbose:
            self._log(f"推演编排器初始化完成")
            self._log(f"  模型: {model_id}")
            self._log(f"  总回合数: {self.api.get_max_rounds()}")
            self._log(f"  胜利分数阈值: {self.api.session.victory_threshold}")

    @classmethod
    def from_saved_state(cls, saved_data: Dict[str, Any]) -> "WargameOrchestrator":
        """
        从保存的推演数据恢复编排器。
        saved_data 需包含: battlefield_meta, state, orchestrator_meta
        """
        battlefield_meta = saved_data.get("battlefield_meta", {})
        state = saved_data.get("state", {})
        orch_meta = saved_data.get("orchestrator_meta", {})
        session = create_session_from_saved_state(state, battlefield_meta)
        api = WargameAPI(session)
        model_id = orch_meta.get("model_id", "deepseek-chat")
        self = cls.__new__(cls)
        self.verbose = orch_meta.get("verbose", False)
        self.model_id = model_id
        self.state_dir = orch_meta.get("state_dir")
        self.red_mode = orch_meta.get("red_mode", "ai")
        self.blue_mode = orch_meta.get("blue_mode", "ai")
        self._battlefield_meta = battlefield_meta
        self.api = api
        self.referee = create_referee_agent(api, model_id)
        self.red_staff = create_red_staff_agent(api, model_id)
        self.blue_staff = create_blue_staff_agent(api, model_id)
        self.history = orch_meta.get("history", [])
        self._wargame_session_id = str(uuid.uuid4())
        self._phase = orch_meta.get("phase", "awaiting_red")
        self._current_round_num = orch_meta.get("current_round_num", 1)
        self._red_orders_done = orch_meta.get("red_orders_done", False)
        self._blue_orders_done = orch_meta.get("blue_orders_done", False)
        self._ai_lock = threading.Lock()
        self._round_start_action_snapshot = None
        self._take_round_start_action_snapshot()
        return self
    
    def _log(self, message: str) -> None:
        """输出日志"""
        if self.verbose:
            print(message)

    def _take_round_start_action_snapshot(self) -> None:
        """在回合开始时保存所有单位的动作字段与状态，供玩家视角屏蔽对方本回合即时更新。"""
        action_keys = ("_march_target", "_attack_target", "_retreat_target", "_scout_targets", "_march_path", "_march_path_index")
        self._round_start_action_snapshot = {}
        for uid, unit in self.api.session._real_units.items():
            entry = {}
            for k in action_keys:
                v = unit.get(k)
                if isinstance(v, list):
                    entry[k] = list(v)
                else:
                    entry[k] = v
            entry["status"] = unit.get("status")
            self._round_start_action_snapshot[uid] = entry

    def get_round_start_action_snapshot(self) -> Optional[Dict[str, Dict[str, Any]]]:
        """返回回合初动作快照，供 api_player_view 屏蔽敌方本回合操作。"""
        return self._round_start_action_snapshot

    def _record(
        self,
        round_num: int,
        phase: str,
        agent: str,
        content: Any
    ) -> None:
        """记录推演历史。智能体（参谋、裁判）返回 RunOutput 时，仅提取其 content 字段"""
        if hasattr(content, "content") and content.content is not None:
            content = str(content.content)
        else:
            content = str(content)
        self.history.append({
            "round": round_num,
            "phase": phase,
            "agent": agent,
            "content": content,
        })
    
    def get_phase(self) -> Dict[str, Any]:
        """返回当前阶段及模式，供前端判断按钮与自动推进"""
        return {
            "phase": self._phase,
            "red_mode": self.red_mode,
            "blue_mode": self.blue_mode,
        }
    
    def run_ai_red_turn(self) -> Dict[str, Any]:
        """红方为 AI 时执行，下达指令并推进到 awaiting_blue"""
        if self._phase != "awaiting_red" or self.red_mode != "ai":
            return {"phase": self._phase, "message": "无需执行"}
        if not self._ai_lock.acquire(blocking=False):
            return {"phase": self._phase, "message": "正在执行中，请稍候"}
        try:
            return self._run_ai_red_impl()
        finally:
            self._ai_lock.release()

    def _run_ai_red_impl(self) -> Dict[str, Any]:
        self._log(f"\n【红方参谋】制定作战计划...")
        session_id = f"{self._wargame_session_id}_red"
        display_round = self.api.get_current_round() + 1
        red_orders = self.red_staff.run(
            f"这是第 {display_round} 回合，请观察战场态势并为己方单位下达指令。"
            f"先使用 get_visible_situation 和 get_my_units 了解情况，"
            f"然后为每个可行动的单位下达合适的指令。",
            session_id=session_id,
        )
        self._log(str(red_orders))
        self._record(self._current_round_num, "red_orders", "red_staff", red_orders)
        self._red_orders_done = True
        self._phase = "awaiting_blue"
        return {"phase": self._phase, "content": str(red_orders)}

    def run_ai_blue_turn(self) -> Dict[str, Any]:
        """蓝方为 AI 时执行，下达指令并推进到 round_ready"""
        if self._phase != "awaiting_blue" or self.blue_mode != "ai":
            return {"phase": self._phase, "message": "无需执行"}
        if not self._ai_lock.acquire(blocking=False):
            return {"phase": self._phase, "message": "正在执行中，请稍候"}
        try:
            return self._run_ai_blue_impl()
        finally:
            self._ai_lock.release()

    def _run_ai_blue_impl(self) -> Dict[str, Any]:
        self._log(f"\n【蓝方参谋】制定防御部署...")
        session_id = f"{self._wargame_session_id}_blue"
        # 使用 session.current_round（与 get_visible_situation 一致），避免蓝方看到回合数多 1
        display_round = self.api.get_current_round() + 1
        blue_orders = self.blue_staff.run(
            f"这是第 {display_round} 回合，请观察战场态势并为己方单位下达指令。"
            f"先使用 get_visible_situation 和 get_my_units 了解情况，"
            f"然后为每个可行动的单位下达合适的指令。",
            session_id=session_id,
        )
        self._log(str(blue_orders))
        self._record(self._current_round_num, "blue_orders", "blue_staff", blue_orders)
        self._blue_orders_done = True
        self._phase = "round_ready"
        return {"phase": self._phase, "content": str(blue_orders)}
    
    def submit_orders(self, side: str, orders: List[Dict[str, Any]]) -> Dict[str, Any]:
        """人类提交指令，仅执行指令，不推进阶段"""
        phase_key = "red_orders" if side == "red" else "blue_orders"
        agent_key = "red_staff" if side == "red" else "blue_staff"
        if side == "red" and self._phase == "awaiting_red":
            for o in orders:
                cmd = o.get("command_type")
                unit_id = o.get("unit_id")
                kwargs = {k: v for k, v in o.items() if k not in ("command_type", "unit_id")}
                result = self.api.execute_command(side, cmd, unit_id, **kwargs)
                if not result.get("success"):
                    return {"phase": self._phase, "success": False, "message": result.get("message", "执行失败")}
            _clear_stale_attack_targets(self.api, side, orders)
            self._record_human_orders(side, orders, phase_key, agent_key)
            return {"phase": self._phase, "success": True}
        if side == "blue" and self._phase == "awaiting_blue":
            for o in orders:
                cmd = o.get("command_type")
                unit_id = o.get("unit_id")
                kwargs = {k: v for k, v in o.items() if k not in ("command_type", "unit_id")}
                result = self.api.execute_command(side, cmd, unit_id, **kwargs)
                if not result.get("success"):
                    return {"phase": self._phase, "success": False, "message": result.get("message", "执行失败")}
            _clear_stale_attack_targets(self.api, side, orders)
            self._record_human_orders(side, orders, phase_key, agent_key)
            return {"phase": self._phase, "success": True}
        return {"phase": self._phase, "success": False, "message": f"当前阶段 {self._phase} 不接受 {side} 指令"}

    def _record_human_orders(
        self, side: str, orders: List[Dict[str, Any]], phase: str, agent: str
    ) -> None:
        """人类指令提交成功后，调用操作总结 Agent 并记录，失败时回退为模板汇总"""
        try:
            summary = summarize_orders(side, orders, model_id=self.model_id)
            self._record(self._current_round_num, phase, agent, summary)
        except Exception as e:
            if self.verbose:
                self._log(f"操作总结 Agent 调用失败: {e}，使用模板汇总")
            side_cn = "红方" if side == "red" else "蓝方"
            fallback = f"{side_cn}人类玩家下达了 {len(orders)} 条指令。"
            self._record(self._current_round_num, phase, agent, fallback)

    def end_round(self, side: str) -> Dict[str, Any]:
        """人类点击回合结束，推进阶段。人 vs 人需双方都点；人 vs AI 人类点击后自动跑对方 AI 并裁判"""
        if side == "red" and self._phase == "awaiting_red":
            self._red_orders_done = True
            self._phase = "awaiting_blue"
            if self.blue_mode == "ai":
                with self._ai_lock:
                    run_result = self._run_ai_blue_impl()
                if run_result.get("phase") == "round_ready":
                    return self.resolve_round()
            return {"phase": self._phase, "success": True}
        if side == "blue" and self._phase == "awaiting_blue":
            self._blue_orders_done = True
            self._phase = "round_ready"
            return self.resolve_round()
        return {"phase": self._phase, "success": False, "message": f"当前阶段 {self._phase} 无法由 {side} 结束回合"}
    
    def resolve_round(self) -> Dict[str, Any]:
        """战斗结算、得分更新、胜负检查、推进回合"""
        if self._phase != "round_ready":
            return {"phase": self._phase, "message": "双方指令未收集完毕"}
        from .referee_toolkit import RefereeToolkit, format_combat_result_for_display
        toolkit = RefereeToolkit(self.api)
        self._log("\n【裁判】计算战斗结果...")
        combat_result = toolkit.resolve_round_combat()
        formatted = format_combat_result_for_display(combat_result)
        self._record(self._current_round_num, "combat_resolution", "referee", formatted)
        self._log(combat_result)
        self._log("\n【裁判】更新得分...")
        added = self.api.update_score_from_captured_points()
        self._record(self._current_round_num, "score_update", "referee", str(added))
        self._log("\n【裁判】检查胜负...")
        victory_status = self.api.check_victory()
        self._record(self._current_round_num, "victory_check", "referee", victory_status)
        self._log(victory_status)
        if victory_status != "ongoing":
            self._phase = "game_over"
        else:
            self._log("\n【裁判】推进到下一回合...")
            self.api.advance_round()
            self._record(self._current_round_num, "advance_round", "referee", "ok")
            self._red_orders_done = False
            self._blue_orders_done = False
            self._current_round_num += 1
            self._phase = "awaiting_red"
            self._take_round_start_action_snapshot()
        return {"phase": self._phase, "victory_status": victory_status}
    
    def run_round(self, round_num: int) -> str:
        """
        执行一个完整回合
        
        流程：
        1. 裁判总结战场态势
        2. 红方参谋下达指令
        3. 蓝方参谋下达指令
        4. 裁判计算战斗结果
        5. 裁判更新得分
        6. 裁判检查胜负条件
        
        Args:
            round_num: 回合号（从 1 开始）
            
        Returns:
            胜负状态: "attacker_win" | "defender_win" | "ongoing"
        """
        self._log(f"\n{'='*60}")
        self._log(f"第 {round_num} 回合")
        self._log(f"{'='*60}\n")
        
        # 1. 裁判总结战场态势
        self._log("【裁判】战场态势总结...")
        referee_summary = self.referee.run(
            f"这是第 {round_num} 回合开始，请使用 get_battlefield_status 获取战场态势，"
            f"然后向双方通报当前局势。"
        )
        self._log(str(referee_summary))
        self._record(round_num, "referee_summary", "referee", referee_summary)
        
        # 2. 红方参谋下达指令
        self._log("\n【红方参谋】制定作战计划...")
        red_session_id = f"{self._wargame_session_id}_red"
        red_orders = self.red_staff.run(
            f"这是第 {round_num} 回合，请观察战场态势并为己方单位下达指令。"
            f"先使用 get_visible_situation 和 get_my_units 了解情况，"
            f"然后为每个可行动的单位下达合适的指令。",
            session_id=red_session_id,
        )
        self._log(str(red_orders))
        self._record(round_num, "red_orders", "red_staff", red_orders)
        
        # 3. 蓝方参谋下达指令
        self._log("\n【蓝方参谋】制定防御部署...")
        blue_session_id = f"{self._wargame_session_id}_blue"
        blue_orders = self.blue_staff.run(
            f"这是第 {round_num} 回合，请观察战场态势并为己方单位下达指令。"
            f"先使用 get_visible_situation 和 get_my_units 了解情况，"
            f"然后为每个可行动的单位下达合适的指令。",
            session_id=blue_session_id,
        )
        self._log(str(blue_orders))
        self._record(round_num, "blue_orders", "blue_staff", blue_orders)
        
        # 4. 裁判计算战斗结果
        self._log("\n【裁判】计算战斗结果...")
        combat_result = self.referee.run(
            f"双方已下达指令，请使用 resolve_round_combat 计算本回合所有战斗的损伤结果，"
            f"然后报告战斗情况。"
        )
        self._log(str(combat_result))
        self._record(round_num, "combat_resolution", "referee", combat_result)
        
        # 5. 裁判更新得分
        self._log("\n【裁判】更新得分...")
        score_result = self.referee.run(
            "请使用 update_scores 更新得分点占领情况和进攻方得分。"
        )
        self._log(str(score_result))
        self._record(round_num, "score_update", "referee", score_result)
        
        # 6. 裁判检查胜负条件
        self._log("\n【裁判】检查胜负条件...")
        victory_result = self.referee.run(
            "请使用 check_victory_condition 检查是否有一方达成胜利条件。"
        )
        self._log(str(victory_result))
        self._record(round_num, "victory_check", "referee", victory_result)
        
        # 返回胜负状态
        return self.api.check_victory()
    
    def run_simulation(
        self,
        max_rounds: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        运行完整推演
        
        Args:
            max_rounds: 最大回合数限制（用于演示，不指定则按战场配置）
            
        Returns:
            推演结果摘要
        """
        if max_rounds is None:
            max_rounds = self.api.get_max_rounds()
        
        self._log("=" * 60)
        self._log("兵棋推演开始")
        self._log("=" * 60)
        
        victory_status = "ongoing"
        final_round = 0
        
        while True:
            current_round = self.api.get_current_round()
            
            # 检查是否达到最大回合数
            if current_round >= max_rounds:
                victory_status = self.api.check_victory()
                break
            
            # 执行一个回合
            final_round = current_round + 1
            victory_status = self.run_round(final_round)
            
            # 每回合执行后导出状态为 JSON
            if self.state_dir:
                state_path = Path(self.state_dir)
                state_path.mkdir(parents=True, exist_ok=True)
                state_data = export_battlefield_state(
                    self._battlefield_meta, self.api.session
                )
                out_file = state_path / f"wargame_state_round_{final_round:02d}.json"
                with open(out_file, "w", encoding="utf-8") as f:
                    json.dump(state_data, f, ensure_ascii=False, indent=2)
                self._log(f"  回合状态已保存: {out_file}")
            
            # 检查胜负
            if victory_status != "ongoing":
                break
            
            # 推进到下一回合
            self._log("\n【裁判】推进到下一回合...")
            advance_result = self.referee.run(
                "请使用 advance_to_next_round 推进到下一回合。"
            )
            self._log(str(advance_result))
            self._record(final_round, "advance_round", "referee", str(advance_result))
        
        # 宣布结果
        self._log(f"\n{'='*60}")
        if victory_status == "attacker_win":
            self._log("推演结束：红方（进攻方）胜利！")
            winner = "red"
        elif victory_status == "defender_win":
            self._log("推演结束：蓝方（防御方）胜利！")
            winner = "blue"
        else:
            self._log("推演结束：平局（达到最大回合数）")
            winner = "draw"
        self._log(f"{'='*60}")
        
        # 构造结果摘要
        result = {
            "victory_status": victory_status,
            "winner": winner,
            "final_round": final_round,
            "max_rounds": max_rounds,
            "attacker_score": self.api.get_attacker_score(),
            "victory_threshold": self.api.session.victory_threshold,
            "captured_score_points": list(self.api.session.captured_score_points),
            "history_length": len(self.history),
        }
        
        return result
    
    def save_history(
        self,
        output_path: str = "wargame_history.json"
    ) -> str:
        """
        保存推演历史
        
        Args:
            output_path: 输出文件路径
            
        Returns:
            实际保存的文件路径
        """
        output_path = Path(output_path)
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)
        
        self._log(f"\n推演历史已保存到: {output_path}")
        return str(output_path)
    
    def get_summary(self) -> Dict[str, Any]:
        """
        获取当前推演状态摘要
        
        Returns:
            包含回合、得分、单位等信息的摘要
        """
        return self.api.get_battlefield_summary()
