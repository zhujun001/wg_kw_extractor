"""
游戏状态内存存储与持久化
以 game_id 为 key 保存进行中的游戏
支持保存到 data/wargame_saves/ 目录
"""

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

TZ_EAST8 = timezone(timedelta(hours=8))

from django.conf import settings
from wargame.session import export_battlefield_state

from agents.wargame_orchestrator import WargameOrchestrator

_GAMES: Dict[str, Dict[str, Any]] = {}

# 保存目录：项目根目录下的 data/wargame_saves
BASE_DIR = Path(settings.BASE_DIR)
WARGAME_SAVES_DIR = BASE_DIR / "data" / "wargame_saves"
BATTLEFIELD_MAPS_DIR = BASE_DIR / "data" / "battlefield_maps"


def _ensure_saves_dir() -> Path:
    """确保保存目录存在"""
    WARGAME_SAVES_DIR.mkdir(parents=True, exist_ok=True)
    return WARGAME_SAVES_DIR


def _build_game_data(
    game_id: str,
    orchestrator: WargameOrchestrator,
    created_at: Optional[str] = None,
    name: Optional[str] = None,
) -> Dict[str, Any]:
    """从编排器构建可持久化的游戏数据"""
    state = export_battlefield_state(
        orchestrator._battlefield_meta, orchestrator.api.session
    )
    if not created_at:
        created_at = datetime.now(TZ_EAST8).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    return {
        "game_id": game_id,
        "created_at": created_at,
        "name": name if name is not None else "",
        "battlefield_meta": orchestrator._battlefield_meta,
        "state": state,
        "orchestrator_meta": {
            "phase": orchestrator._phase,
            "red_mode": orchestrator.red_mode,
            "blue_mode": orchestrator.blue_mode,
            "history": orchestrator.history,
            "red_orders_done": orchestrator._red_orders_done,
            "blue_orders_done": orchestrator._blue_orders_done,
            "current_round_num": orchestrator._current_round_num,
            "model_id": orchestrator.model_id,
            "verbose": orchestrator.verbose,
            "state_dir": orchestrator.state_dir,
        },
    }


def save_game_to_disk(game_id: str, game_data: Dict[str, Any]) -> None:
    """将 game_data 写入 {game_id}.json"""
    _ensure_saves_dir()
    path = WARGAME_SAVES_DIR / f"{game_id}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(game_data, f, ensure_ascii=False, indent=2)


def load_game_from_disk(game_id: str) -> Optional[Dict[str, Any]]:
    """从磁盘读取 JSON 并返回"""
    path = WARGAME_SAVES_DIR / f"{game_id}.json"
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def _format_display_name(created_at: str, custom_name: Optional[str] = None) -> str:
    """无自定义名称时，用 created_at 格式化为 推演 YYYY-MM-DD HH:mm"""
    if custom_name and custom_name.strip():
        return custom_name.strip()
    if not created_at:
        return "推演"
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        return dt.strftime("推演 %Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return created_at or "推演"


def list_saved_games() -> List[Dict[str, Any]]:
    """遍历目录，返回 [{game_id, created_at, name, phase, current_round, ...}] 元信息。按最近更新时间排序"""
    _ensure_saves_dir()
    result = []
    for path in WARGAME_SAVES_DIR.glob("*.json"):
        game_id = path.stem
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        orch_meta = data.get("orchestrator_meta", {})
        created_at = data.get("created_at", "")
        custom_name = data.get("name") or ""
        mtime = path.stat().st_mtime if path.exists() else 0
        result.append({
            "game_id": game_id,
            "created_at": created_at,
            "updated_at": mtime,
            "name": custom_name,
            "display_name": _format_display_name(created_at, custom_name),
            "phase": orch_meta.get("phase", "awaiting_red"),
            "current_round": orch_meta.get("current_round_num", 1),
            "red_mode": orch_meta.get("red_mode", "ai"),
            "blue_mode": orch_meta.get("blue_mode", "ai"),
        })
    result.sort(key=lambda x: x.get("updated_at", 0), reverse=True)
    return result


def rename_game(game_id: str, name: str) -> bool:
    """重命名推演。更新磁盘 JSON 和内存中的 name。成功返回 True"""
    data = load_game_from_disk(game_id)
    if not data:
        return False
    data["name"] = (name or "").strip()
    save_game_to_disk(game_id, data)
    if game_id in _GAMES:
        _GAMES[game_id]["name"] = data["name"]
    return True


def delete_game_from_disk(game_id: str) -> bool:
    """删除对应 JSON 文件，成功返回 True"""
    path = WARGAME_SAVES_DIR / f"{game_id}.json"
    if path.exists():
        try:
            path.unlink()
            return True
        except OSError:
            return False
    return False


def create_game(
    orchestrator: WargameOrchestrator, phase: str = "awaiting_red"
) -> str:
    """创建游戏，返回 game_id，并持久化到磁盘"""
    game_id = str(uuid.uuid4())
    created_at = datetime.now(TZ_EAST8).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    _GAMES[game_id] = {
        "orchestrator": orchestrator,
        "phase": phase,
        "red_orders_done": False,
        "blue_orders_done": False,
        "created_at": created_at,
        "name": "",
    }
    game_data = _build_game_data(game_id, orchestrator, created_at, "")
    save_game_to_disk(game_id, game_data)
    return game_id


def get_game(game_id: str) -> Optional[Dict[str, Any]]:
    """获取游戏。若内存中无，则从磁盘加载并恢复编排器后放入 _GAMES"""
    if game_id in _GAMES:
        return _GAMES[game_id]
    saved_data = load_game_from_disk(game_id)
    if not saved_data:
        return None
    try:
        orch = WargameOrchestrator.from_saved_state(saved_data)
    except Exception:
        return None
    created_at = saved_data.get("created_at", "")
    name = saved_data.get("name", "")
    _GAMES[game_id] = {
        "orchestrator": orch,
        "phase": orch._phase,
        "red_orders_done": orch._red_orders_done,
        "blue_orders_done": orch._blue_orders_done,
        "created_at": created_at,
        "name": name,
    }
    return _GAMES[game_id]


def update_game_phase(game_id: str, phase: str) -> None:
    """更新游戏阶段"""
    if game_id in _GAMES:
        _GAMES[game_id]["phase"] = phase


def save_current_game(game_id: str) -> bool:
    """将当前游戏状态保存到磁盘。成功返回 True"""
    g = _GAMES.get(game_id)
    if not g:
        return False
    orch = g.get("orchestrator")
    if not orch:
        return False
    created_at = g.get("created_at")
    name = g.get("name", "")
    game_data = _build_game_data(game_id, orch, created_at, name)
    save_game_to_disk(game_id, game_data)
    return True


def remove_game_from_memory(game_id: str) -> None:
    """从内存中移除游戏（不删除磁盘文件）"""
    _GAMES.pop(game_id, None)


# =============================================================================
# 战场地图存储
# =============================================================================


def _ensure_battlefield_maps_dir() -> Path:
    """确保战场地图目录存在"""
    BATTLEFIELD_MAPS_DIR.mkdir(parents=True, exist_ok=True)
    return BATTLEFIELD_MAPS_DIR


def list_battlefield_maps() -> List[Dict[str, Any]]:
    """遍历战场地图目录，返回元信息列表，按最近更新时间排序"""
    _ensure_battlefield_maps_dir()
    result = []
    for path in BATTLEFIELD_MAPS_DIR.glob("*.json"):
        battlefield_id = path.stem
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        battlefield = data.get("battlefield", {})
        width = battlefield.get("width", 0)
        height = battlefield.get("height", 0)
        mtime = path.stat().st_mtime if path.exists() else 0
        result.append({
            "battlefield_id": battlefield_id,
            "name": data.get("name", ""),
            "created_at": data.get("created_at", ""),
            "width": width,
            "height": height,
            "updated_at": mtime,
        })
    result.sort(key=lambda x: x.get("updated_at", 0), reverse=True)
    return result


def save_battlefield_map(name: str, battlefield: Dict[str, Any]) -> str:
    """保存战场地图，返回 battlefield_id"""
    _ensure_battlefield_maps_dir()
    battlefield_id = str(uuid.uuid4())
    created_at = datetime.now(TZ_EAST8).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    data = {
        "battlefield_id": battlefield_id,
        "name": (name or "").strip() or f"战场 {created_at[:10]}",
        "created_at": created_at,
        "battlefield": battlefield,
    }
    path = BATTLEFIELD_MAPS_DIR / f"{battlefield_id}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return battlefield_id


def load_battlefield_map(battlefield_id: str) -> Optional[Dict[str, Any]]:
    """加载战场地图，返回完整 battlefield 数据"""
    path = BATTLEFIELD_MAPS_DIR / f"{battlefield_id}.json"
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data.get("battlefield")
    except (json.JSONDecodeError, OSError):
        return None


def delete_battlefield_map(battlefield_id: str) -> bool:
    """删除战场地图，成功返回 True"""
    path = BATTLEFIELD_MAPS_DIR / f"{battlefield_id}.json"
    if path.exists():
        try:
            path.unlink()
            return True
        except OSError:
            return False
    return False
