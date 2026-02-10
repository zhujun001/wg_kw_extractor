## API Documentation

### 兵棋推演沙盘 API（第十一节完整接口）

供智能体与裁判调用的统一 Python 接口，详见 `wargame.api` 模块。

> **详细参考文档：** [wargame_api_reference.md](./wargame_api_reference.md) — 包含完整参数说明与使用示例

**损伤计算（独立调用）：**
- `get_base_damage(attacker_type, target_type, distance, fire_power)` — 基础损伤
- `get_terrain_fort_modifier(terrain_type, fort_level)` — 地形+堡垒防御系数
- `get_quality_modifier(experience, morale, organization)` — 素质系数
- `get_status_modifier(unit_status)` — 状态系数
- `compute_actual_damage(...)` — 实际损伤
- `apply_damage(unit, actual_damage)` — 应用损伤到单位
- `resolve_engagement(attackers, defenders, cell_terrain, distance)` — 完整打击计算

**情报与得分（需 WargameSession 或 WargameAPI）：**
- `WargameAPI(session)` — 封装会话的 API 门面
- `get_visible_units(side, round)` — 可见单位列表
- `get_unit_estimate(side, unit_id)` — 单位情报
- `update_intel(recon_results, combat_results, round)` — 更新情报视图
- `get_cell_intel_level(side, cell_id)` — 格子情报等级
- `get_score_points_config()` — 得分点配置
- `get_current_round()` / `get_max_rounds()` — 回合信息
- `get_attacker_score(side)` — 进攻方得分
- `is_cell_occupied_by_side(cell_id, side)` — 占领判定
- `update_score_from_captured_points(round)` — 得分结算
- `check_victory(round)` — 胜负判定

**使用示例：**
```python
from wargame.api import WargameAPI, create_session_from_battlefield

session = create_session_from_battlefield(battlefield_data)
api = WargameAPI(session)
visible = api.get_visible_units("red")
result = api.check_victory()
```

### Django REST Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /api/users/ | List users |
| POST | /api/users/ | Create user |

## Database Schema

Describe your models and relationships.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| SECRET_KEY | Django secret key | - |
| DEBUG | Debug mode | False |
