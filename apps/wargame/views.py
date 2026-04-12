"""
兵棋推演 REST API 视图
供 React 前端调用
"""

import json
import os
from pathlib import Path
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie
from django.core.serializers.json import DjangoJSONEncoder

from wargame.session import export_battlefield_state
from wargame.commands import _get_adjacent_cell_ids
from agents.wargame_orchestrator import WargameOrchestrator
from agents.content_extraction_agent import (
    extract_content,
    load_text_from_content_json,
    persist_graph_for_content_file,
)
from . import store
create_game = store.create_game
delete_battlefield_map = store.delete_battlefield_map
delete_game_from_disk = store.delete_game_from_disk
get_game = store.get_game
list_battlefield_maps = store.list_battlefield_maps
load_battlefield_map = store.load_battlefield_map
list_saved_games = store.list_saved_games
remove_game_from_memory = store.remove_game_from_memory
rename_game = store.rename_game
save_battlefield_map = store.save_battlefield_map
save_current_game = store.save_current_game


def _game_or_404(game_id: str):
    g = get_game(game_id)
    if not g:
        return None, JsonResponse({"error": "游戏不存在"}, status=404)
    return g, None


class SetSafeJSONEncoder(DjangoJSONEncoder):
    """JSON 编码器：将 set/frozenset 转为 list"""

    def default(self, obj):
        if isinstance(obj, (set, frozenset)):
            return list(obj)
        return super().default(obj)


@csrf_exempt
@require_http_methods(["POST"])
def api_create(request):
    """创建游戏。Body: { battlefield: {...}, red_mode, blue_mode }"""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    battlefield = body.get("battlefield")
    if not battlefield:
        return JsonResponse({"error": "缺少 battlefield"}, status=400)
    red_mode = body.get("red_mode", "ai")
    blue_mode = body.get("blue_mode", "ai")
    try:
        orch = WargameOrchestrator(
            battlefield=battlefield,
            red_mode=red_mode,
            blue_mode=blue_mode,
            verbose=False,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)
    phase_info = orch.get_phase()
    game_id = create_game(orch, phase_info["phase"])
    return JsonResponse({
        "game_id": game_id,
        **phase_info,
    })


@require_http_methods(["GET"])
def api_phase(request, game_id):
    """获取当前阶段及模式"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    orch = g["orchestrator"]
    return JsonResponse(orch.get_phase())


@require_http_methods(["GET"])
def api_player_view(request, game_id):
    """玩家视角（带迷雾）。Query: side=red|blue"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    side = request.GET.get("side", "red")
    if side not in ("red", "blue"):
        return JsonResponse({"error": "side 必须为 red 或 blue"}, status=400)
    orch = g["orchestrator"]
    api = orch.api
    snapshot = getattr(orch, "get_round_start_action_snapshot", lambda: None)() or None
    visible = api.get_visible_units(side)
    units = api.get_my_units(side)
    score_config = api.get_score_points_config()
    captured = list(api.session.captured_score_points)
    enemy_with_actions = []
    action_keys = ("_march_target", "_attack_target", "_retreat_target", "_scout_targets", "_march_path", "_march_path_index")
    for u in visible.get("enemy", []):
        uid = u.get("_uid") or u.get("id") or u.get("name")
        unit_obj = api.session._real_units.get(uid) if uid else None
        rec = dict(u)
        if unit_obj:
            if snapshot and uid and uid in snapshot:
                for k in action_keys:
                    rec[k] = snapshot[uid].get(k)
                if "status" in snapshot[uid]:
                    rec["status"] = snapshot[uid]["status"]
            else:
                rec["_march_target"] = unit_obj.get("_march_target")
                rec["_march_path"] = unit_obj.get("_march_path")
                rec["_march_path_index"] = unit_obj.get("_march_path_index")
                rec["_attack_target"] = unit_obj.get("_attack_target")
                rec["_retreat_target"] = unit_obj.get("_retreat_target")
        enemy_with_actions.append(rec)
    # 按 cell_id 汇总可见单位（含 own_estimates，使撤退中单位仍显示在地图上）
    units_by_cell = {}
    for u in visible.get("own", []) + visible.get("own_estimates", []) + enemy_with_actions:
        cid = u.get("cell_id") or u.get("cell")
        if cid:
            units_by_cell.setdefault(cid, []).append(u)
    # 战争迷雾：可见区域 = 本方部队占据格 + 其邻近格 + 正在被侦察的目标格
    own_cell_ids = set()
    for u in visible.get("own", []) + visible.get("own_estimates", []):
        cid = u.get("cell_id") or u.get("cell")
        if cid:
            own_cell_ids.add(cid)
    adjacent_cell_ids = set()
    for cid in own_cell_ids:
        adjacent_cell_ids.update(_get_adjacent_cell_ids(cid, api.session))
    visible_cell_ids = own_cell_ids | adjacent_cell_ids
    # 正在被侦察的目标格在被侦察的回合内取消迷雾
    for uid, unit in api.session._real_units.items():
        if unit.get("party") != side:
            continue
        if unit.get("status") != "advance_scouting":
            continue
        targets = unit.get("_scout_targets") or []
        for cid in targets:
            if cid in api.session.cells:
                visible_cell_ids.add(cid)

    cells = {}
    for cid, cell in api.session.cells.items():
        cells[cid] = {
            "cell_id": cid,
            "row": cell.get("row", 0),
            "col": cell.get("col", 0),
            "terrain": cell.get("terrain", "plain"),
            "score_point": cell.get("score_point", False),
            "score_value": cell.get("score_value", 0),
            "fortress_level": cell.get("fortress_level", 0),
            "logistics_level": cell.get("logistics_level", 0.5),
            "transportation_level": cell.get("transportation_level", 0.5),
            "transportation": cell.get("transportation"),
            "units": units_by_cell.get(cid, []),
            "fogged": cid not in visible_cell_ids,
        }
    my_units_with_actions = []
    for u in units:
        uid = u.get("id") or u.get("name")
        unit_obj = api.session._real_units.get(uid)
        rec = {
            **u,
            "reachable_cells": api.get_reachable_cells(side, uid),
            "attackable_cells": api.get_attackable_cells(side, uid),
            "scoutable_cells": api.get_scoutable_cells(side, uid),
        }
        if unit_obj:
            rec["_march_target"] = unit_obj.get("_march_target")
            rec["_march_path"] = unit_obj.get("_march_path")
            rec["_march_path_index"] = unit_obj.get("_march_path_index")
            rec["_attack_target"] = unit_obj.get("_attack_target")
            rec["_retreat_target"] = unit_obj.get("_retreat_target")
        my_units_with_actions.append(rec)
    weather_data = api.get_weather()
    weather_current = weather_data.get("weather_current", {"round": 0, "weather": "clear", "wind_level": 0})
    data = {
        "side": side,
        "current_round": api.get_current_round(),
        "max_rounds": api.get_max_rounds(),
        "attacker_score": api.get_attacker_score(),
        "victory_threshold": api.session.victory_threshold,
        "victory_status": api.check_victory(),
        "weather": weather_current,
        "own_units": visible.get("own", []) + visible.get("own_estimates", []),
        "enemy_units": enemy_with_actions,
        "my_units": my_units_with_actions,
        "cells": cells,
        "score_points": [
            {"cell_id": cid, "value": pts, "captured": cid in captured}
            for cid, pts in score_config.items()
        ],
        "grid_type": getattr(api.session, "grid_type", "hex"),
    }
    return JsonResponse(data, encoder=SetSafeJSONEncoder)


@require_http_methods(["GET"])
def api_referee_view(request, game_id):
    """裁判视角（无迷雾）"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    orch = g["orchestrator"]
    api = orch.api
    state = export_battlefield_state(orch._battlefield_meta, api.session)
    all_units = api.get_all_units(side=None)
    units_with_actions = []
    for u in all_units:
        uid = u.get("id") or u.get("name")
        unit_obj = api.session._real_units.get(uid)
        rec = dict(u)
        if unit_obj:
            rec["_march_target"] = unit_obj.get("_march_target")
            rec["_march_path"] = unit_obj.get("_march_path")
            rec["_march_path_index"] = unit_obj.get("_march_path_index")
            rec["_attack_target"] = unit_obj.get("_attack_target")
            rec["_retreat_target"] = unit_obj.get("_retreat_target")
        units_with_actions.append(rec)
    current_round = api.get_current_round()
    weather_data = api.get_weather()
    weather_current = weather_data.get("weather_current", {"round": 0, "weather": "clear", "wind_level": 0})
    return JsonResponse({
        "state": state,
        "all_units": units_with_actions,
        "summary": api.get_battlefield_summary(),
        "agent_output": orch.history,
        "current_round": current_round,
        "weather": weather_current,
        "red_mode": orch.red_mode,
        "blue_mode": orch.blue_mode,
        "grid_type": getattr(api.session, "grid_type", "hex"),
    }, encoder=SetSafeJSONEncoder)


@csrf_exempt
@require_http_methods(["POST"])
def api_end_round(request, game_id):
    """人类点击回合结束。Body: { side: "red" | "blue" }"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    side = body.get("side")
    if side not in ("red", "blue"):
        return JsonResponse({"error": "side 必须为 red 或 blue"}, status=400)
    orch = g["orchestrator"]
    result = orch.end_round(side)
    if result.get("success", True):
        save_current_game(game_id)
    return JsonResponse(result)


@csrf_exempt
@require_http_methods(["POST"])
def api_submit_orders(request, game_id):
    """人类提交指令。Body: { side, orders: [{ command_type, unit_id, ... }] }"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    side = body.get("side")
    orders = body.get("orders", [])
    if side not in ("red", "blue"):
        return JsonResponse({"error": "side 必须为 red 或 blue"}, status=400)
    orch = g["orchestrator"]
    orders_format = [{"command_type": o.get("command_type"), "unit_id": o.get("unit_id"), **{k: v for k, v in o.items() if k not in ("command_type", "unit_id")}} for o in orders]
    result = orch.submit_orders(side, orders_format)
    return JsonResponse(result)


@csrf_exempt
@require_http_methods(["POST"])
def api_run_ai_red(request, game_id):
    """运行红方 AI"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    orch = g["orchestrator"]
    result = orch.run_ai_red_turn()
    return JsonResponse(result)


@csrf_exempt
@require_http_methods(["POST"])
def api_run_ai_blue(request, game_id):
    """运行蓝方 AI"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    orch = g["orchestrator"]
    result = orch.run_ai_blue_turn()
    return JsonResponse(result)


@csrf_exempt
@require_http_methods(["POST"])
def api_resolve_round(request, game_id):
    """战斗结算、推进回合"""
    g, err = _game_or_404(game_id)
    if err:
        return err
    orch = g["orchestrator"]
    result = orch.resolve_round()
    if "phase" in result:
        save_current_game(game_id)
    return JsonResponse(result)


@require_http_methods(["GET"])
def api_list_games(request):
    """获取历史推演列表"""
    games = list_saved_games()
    return JsonResponse({"games": games})


@csrf_exempt
@require_http_methods(["POST"])
def api_load_game(request):
    """载入历史推演。Body: { game_id }"""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    game_id = body.get("game_id")
    if not game_id:
        return JsonResponse({"error": "缺少 game_id"}, status=400)
    g = get_game(game_id)
    if not g:
        return JsonResponse({"error": "推演不存在或无法加载"}, status=404)
    orch = g["orchestrator"]
    return JsonResponse({
        "game_id": game_id,
        "phase": orch._phase,
        "red_mode": orch.red_mode,
        "blue_mode": orch.blue_mode,
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_rename_game(request):
    """重命名推演。Body: { game_id, name }"""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    game_id = body.get("game_id")
    name = body.get("name", "")
    if not game_id:
        return JsonResponse({"error": "缺少 game_id"}, status=400)
    ok = rename_game(game_id, name)
    if not ok:
        return JsonResponse({"error": "推演不存在或重命名失败"}, status=404)
    return JsonResponse({"success": True})


@csrf_exempt
@require_http_methods(["POST"])
def api_delete_game(request):
    """删除推演。Body: { game_id }"""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    game_id = body.get("game_id")
    if not game_id:
        return JsonResponse({"error": "缺少 game_id"}, status=400)
    remove_game_from_memory(game_id)
    ok = delete_game_from_disk(game_id)
    if not ok:
        return JsonResponse({"error": "删除失败"}, status=500)
    return JsonResponse({"success": True})


# =============================================================================
# 战场地图 API
# =============================================================================


@require_http_methods(["GET"])
def api_list_battlefields(request):
    """获取已保存战场列表"""
    maps = list_battlefield_maps()
    return JsonResponse({"battlefields": maps})


@csrf_exempt
@require_http_methods(["POST"])
def api_save_battlefield(request):
    """保存战场。Body: { name, battlefield }"""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    name = body.get("name", "")
    battlefield = body.get("battlefield")
    if not battlefield:
        return JsonResponse({"error": "缺少 battlefield"}, status=400)
    battlefield_id = save_battlefield_map(name, battlefield)
    return JsonResponse({"battlefield_id": battlefield_id})


@require_http_methods(["GET"])
def api_get_battlefield(request, battlefield_id):
    """加载指定战场"""
    battlefield = load_battlefield_map(battlefield_id)
    if not battlefield:
        return JsonResponse({"error": "战场不存在"}, status=404)
    return JsonResponse(battlefield, encoder=SetSafeJSONEncoder)


@csrf_exempt
@require_http_methods(["POST"])
def api_delete_battlefield(request):
    """删除战场。Body: { battlefield_id }"""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)
    battlefield_id = body.get("battlefield_id")
    if not battlefield_id:
        return JsonResponse({"error": "缺少 battlefield_id"}, status=400)
    ok = delete_battlefield_map(battlefield_id)
    if not ok:
        return JsonResponse({"error": "删除失败"}, status=500)
    return JsonResponse({"success": True})


@csrf_exempt
@require_http_methods(["POST"])
def api_extract_content(request):
    """
    内容抽取接口

    Body（两种调用方式二选一）:
    1) 直接传文本：
    {
      "text": "...",
      "model_id": "qwen-plus",          # 可选
      "session_id": "custom-session"    # 可选
    }
    2) 从 content 目录读取 JSON 文案：
    {
      "content_file": "1.json",         # 必填，位于 <project_root>/content
      "article_index": 0,               # 可选，默认 0
      "text_field": "raw_text",         # 可选，默认 raw_text
      "model_id": "qwen-plus",          # 可选
      "session_id": "custom-session"    # 可选
    }
    """
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)

    text = str(body.get("text", "")).strip()
    if not text:
        content_file = str(body.get("content_file", "")).strip()
        if not content_file:
            return JsonResponse({"error": "缺少 text 或 content_file"}, status=400)
        article_index = body.get("article_index", 0)
        text_field = str(body.get("text_field", "raw_text")).strip() or "raw_text"
        try:
            article_index = int(article_index)
        except (TypeError, ValueError):
            return JsonResponse({"error": "article_index 必须为整数"}, status=400)

        try:
            text = load_text_from_content_json(
                content_file=content_file,
                article_index=article_index,
                text_field=text_field,
            )
        except Exception as e:
            return JsonResponse({"error": f"读取 content JSON 失败: {e}"}, status=400)

    default_model = os.environ.get("MODEL", "deepseek-chat")
    model_id = str(body.get("model_id", default_model)).strip() or default_model
    session_id = body.get("session_id")
    if session_id is not None:
        session_id = str(session_id).strip() or None

    try:
        result = extract_content(text=text, model_id=model_id, session_id=session_id)

        # 使用 content_file 输入时，按“每个 JSON 文件一张图谱”持久化存储
        if body.get("content_file"):
            content_file = str(body.get("content_file", "")).strip()
            article_index = int(body.get("article_index", 0))
            text_field = str(body.get("text_field", "raw_text")).strip() or "raw_text"
            graph_path = persist_graph_for_content_file(
                extraction_result=result,
                content_file=content_file,
                article_index=article_index,
                text_field=text_field,
                synonym_config_path=str(Path(__file__).resolve().parent.parent.parent / "config" / "entity_synonyms.json"),
            )
            result["graph_path"] = graph_path
            result["graph_id"] = Path(content_file).stem

        return JsonResponse(result, encoder=SetSafeJSONEncoder)
    except Exception as e:
        return JsonResponse({"error": f"内容抽取失败: {e}"}, status=500)
