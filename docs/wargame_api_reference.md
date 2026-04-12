# 兵棋推演沙盘 API 参考文档

本文档详细说明 `wargame.api` 模块中各接口的功能、参数与使用示例。

---

## 目录

1. [快速开始](#快速开始)
2. [会话管理](#会话管理)
3. [损伤计算（独立调用）](#损伤计算独立调用)
4. [WargameAPI 类](#wargameapi-类)
5. [模块级便捷函数](#模块级便捷函数)
6. [情报等级常量](#情报等级常量)

---

## 快速开始

```python
import json
from wargame.api import WargameAPI, create_session_from_battlefield

# 1. 加载战场数据
with open("battlefield_data.json", encoding="utf-8") as f:
    battlefield = json.load(f)

# 2. 创建推演会话
session = create_session_from_battlefield(battlefield)

# 3. 创建 API 实例
api = WargameAPI(session)

# 4. 使用 API
print("当前回合:", api.get_current_round())
print("得分点:", api.get_score_points_config())
print("胜负状态:", api.check_victory())
```

---

## 会话管理

### `create_session_from_battlefield(battlefield: dict) -> WargameSession`

从战场数据字典创建推演会话。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `battlefield` | `dict` | 战场数据，需包含 `grid`、`total_turns`、`attacker_win_score_threshold` |

**返回：** `WargameSession` 实例

**示例：**
```python
from wargame.api import create_session_from_battlefield

battlefield = {
    "grid": [[{"units": [], "score_point": False, "score_value": 0}]],
    "total_turns": 48,
    "attacker_win_score_threshold": 100,
}
session = create_session_from_battlefield(battlefield)
```

### `WargameSession`

推演会话类，维护回合、得分、情报视图等状态。通常通过 `create_session_from_battlefield` 创建。

**主要属性：**
| 属性 | 类型 | 说明 |
|------|------|------|
| `current_round` | `int` | 当前回合号 |
| `attacker_score` | `int` | 进攻方累计得分 |
| `total_turns` | `int` | 总回合数上限 |
| `attacker_side` | `str` | 进攻方阵营（默认 `"red"`） |
| `defender_side` | `str` | 防御方阵营（默认 `"blue"`） |

---

## 损伤计算（独立调用）

以下函数可独立调用，不依赖会话上下文。

### `get_base_damage(attacker_type, target_type, distance, fire_power, *, attack_value, defense_value) -> float`

计算基础损伤值。

**参数：**
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `attacker_type` | `str` | 必填 | 攻击方兵种：`infantry`, `tank`, `artillery`, `drone`, `air_defense`, `mechanized_infantry`, `special_forces`, `electronic_warfare` |
| `target_type` | `str` | 必填 | 目标兵种 |
| `distance` | `float` | `0` | 攻击距离（km） |
| `fire_power` | `float` | `1.0` | 火力强度系数 [0, 1] |
| `attack_value` | `float` | `None` | 自定义攻击值（可选） |
| `defense_value` | `float` | `None` | 自定义防御值（可选） |

**返回：** 基础损伤 [0, 1]

**示例：**
```python
from wargame.api import get_base_damage

# 炮兵对步兵，5km 距离
damage = get_base_damage("artillery", "infantry", distance=5.0, fire_power=1.0)
print(f"基础损伤: {damage:.3f}")

# 无人机对坦克（硬目标），火力减半
damage = get_base_damage("drone", "tank", distance=3.0, fire_power=0.5)
print(f"基础损伤: {damage:.3f}")
```

---

### `get_terrain_fort_modifier(terrain_type, fort_level) -> float`

计算地形与堡垒的综合防御系数 `C_def_env`。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `terrain_type` | `str` | 地形：`plain`, `hill`, `mountain`, `forest`, `jungle`, `river` |
| `fort_level` | `float` | 堡垒等级 [0, 1]，0=无工事，1=完备工事 |

**返回：** 防御系数（值越小，防御方受到的损伤越低）

**示例：**
```python
from wargame.api import get_terrain_fort_modifier

# 平原无工事
c1 = get_terrain_fort_modifier("plain", 0)      # ≈ 1.0
# 山地有堡垒
c2 = get_terrain_fort_modifier("mountain", 0.5) # < 1.0（更强防御）
print(f"平原: {c1:.2f}, 山地+堡垒: {c2:.2f}")
```

---

### `get_quality_modifier(experience, morale, organization) -> float`

计算防御方素质系数 `C_quality`。素质越高，系数越小，损伤越低。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `experience` | `float` | 经验 [0, 1] |
| `morale` | `float` | 士气 [0, 1] |
| `organization` | `float` | 组织度 [0, 1] |

**返回：** 素质系数 (0, 1]

**示例：**
```python
from wargame.api import get_quality_modifier

# 精锐部队（高素质）
c_elite = get_quality_modifier(0.9, 0.9, 0.9)  # 小于 1
# 新兵部队（低素质）
c_rookie = get_quality_modifier(0.3, 0.5, 0.5) # 接近 1
print(f"精锐: {c_elite:.3f}, 新兵: {c_rookie:.3f}")
```

---

### `get_status_modifier(unit_status) -> float`

计算防御方状态系数 `C_status`。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `unit_status` | `str` | 状态：`ready_for_combat`, `defending`, `attacking`, `retreating`, `marching` 等 |

**返回：** 状态系数（>1 表示增伤，<1 表示减伤）

**示例：**
```python
from wargame.api import get_status_modifier

c_defend = get_status_modifier("defending")   # < 1（减伤）
c_retreat = get_status_modifier("retreating") # > 1（增伤）
print(f"防御状态: {c_defend:.2f}, 撤退状态: {c_retreat:.2f}")
```

---

### `compute_actual_damage(base_damage, C_def_env, C_quality, C_status, C_supply_logistics, max_damage) -> float`

计算实际损伤 = 基础损伤 × 各修正系数，并 clamp 到上限。

**参数：**
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `base_damage` | `float` | 必填 | 基础损伤 |
| `C_def_env` | `float` | `1.0` | 地形+堡垒系数 |
| `C_quality` | `float` | `1.0` | 素质系数 |
| `C_status` | `float` | `1.0` | 状态系数 |
| `C_supply_logistics` | `float` | `1.0` | 补给后勤系数 |
| `max_damage` | `float` | `0.4` | 单回合最大损伤上限 |

**返回：** 实际损伤 [0, max_damage]

**示例：**
```python
from wargame.api import compute_actual_damage

actual = compute_actual_damage(
    base_damage=0.5,
    C_def_env=0.7,
    C_quality=0.85,
    C_status=0.9,
    C_supply_logistics=1.0,
)
print(f"实际损伤: {actual:.3f}")
```

---

### `apply_damage(unit, actual_damage, ...) -> dict`

将损伤应用到单位，更新组织度、士气，返回建议新状态。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `unit` | `dict` | 单位字典，需含 `organization_level`, `morale` |
| `actual_damage` | `float` | 实际损伤 |

**返回：** `{"organization_level": float, "morale": float, "suggested_status": str}`

**示例：**
```python
from wargame.api import apply_damage

unit = {"organization_level": 0.8, "morale": 0.7, "status": "defending"}
result = apply_damage(unit, actual_damage=0.3)
print(f"新组织度: {result['organization_level']:.2f}")
print(f"新士气: {result['morale']:.2f}")
print(f"建议状态: {result['suggested_status']}")
```

---

### `resolve_engagement(attackers, defenders, cell_terrain, distance) -> List[dict]`

计算一次完整交战：攻击方列表 → 防御方列表。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `attackers` | `List[dict]` | 攻击方单位列表 |
| `defenders` | `List[dict]` | 防御方单位列表 |
| `cell_terrain` | `dict` | 格子信息：`terrain`, `fortress_level`, `logistics_level` 等 |
| `distance` | `float` | 攻击距离（km） |

**返回：** 各防御方结果列表 `[{"unit": dict, "damage": float, "new_state": str, ...}, ...]`

第一个结果中可能包含 `fortress_damage` 字段：敌方攻击造成的工事等级下降量（与攻击力/防御力比值相关），供裁判在战斗结算时更新格子的 `fortress_level`。

**示例：**
```python
from wargame.api import resolve_engagement

attackers = [
    {"type": "artillery", "status": "ready_for_combat", "experience": 0.8,
     "morale": 0.8, "organization_level": 1.0, "supplies": 300}
]
defenders = [
    {"type": "infantry", "status": "defending", "experience": 0.5,
     "morale": 0.7, "organization_level": 0.8, "supplies": 200}
]
cell = {"terrain": "hill", "fortress_level": 0.3, "logistics_level": 0.5}

results = resolve_engagement(attackers, defenders, cell, distance=5.0)
for r in results:
    print(f"损伤: {r['damage']:.3f}, 新状态: {r['new_state']}")
```

---

## WargameAPI 类

`WargameAPI` 封装了推演会话的所有操作接口，是智能体与裁判的主要入口。

### 创建实例

```python
from wargame.api import WargameAPI, create_session_from_battlefield

session = create_session_from_battlefield(battlefield_data)
api = WargameAPI(session)
```

---

### 情报接口

#### `api.get_visible_units(side, round_num=None) -> dict`

返回某阵营当前可见的单位列表。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `side` | `str` | 阵营：`"red"` 或 `"blue"` |
| `round_num` | `int` | 回合号（可选，默认当前回合） |

**返回：**
```python
{
    "own": [...],          # 己方单位（精确或估计）
    "enemy": [...],        # 敌方单位（估计）
    "own_estimates": [...] # 己方交战中/撤退中单位的估计
}
```

**示例：**
```python
visible = api.get_visible_units("red")
print(f"己方单位数: {len(visible['own'])}")
print(f"发现敌方单位: {len(visible['enemy'])}")
for u in visible["own"][:3]:
    print(f"  - {u.get('name')} @ {u.get('cell_id')}")
```

---

#### `api.get_unit_estimate(side, unit_id) -> Optional[dict]`

返回某阵营对指定单位的情报。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `side` | `str` | 查询方阵营 |
| `unit_id` | `str` | 单位 ID（通常为 `name`） |

**返回：** 单位情报字典，或 `None`（完全未知）

**示例：**
```python
estimate = api.get_unit_estimate("red", "1-3坦克连")
if estimate:
    print(f"估计组织度: {estimate.get('organization_level')}")
else:
    print("该单位情报未知")
```

---

#### `api.update_intel(recon_results=None, combat_results=None, round_num=None)`

根据侦察与战斗接触更新情报视图。在回合结算时调用。

**参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| `recon_results` | `Dict[str, Set[str]]` | 侦察结果：`{阵营: {cell_id, ...}}` |
| `combat_results` | `Dict[str, Any]` | 战斗接触结果 |

**示例：**
```python
# 红方侦察了 0,4 和 0,5 格
api.update_intel(recon_results={"red": {"0,4", "0,5"}})
```

---

#### `api.get_cell_intel_level(side, cell_id) -> str`

返回某阵营对某格的情报等级。

**返回值：**
| 等级 | 常量 | 说明 |
|------|------|------|
| `"unknown"` | `INTEL_UNKNOWN` | 完全未知 |
| `"speculation"` | `INTEL_SPECULATION` | 存在性推测 |
| `"approx_area"` | `INTEL_APPROX_AREA` | 大致区域 |
| `"estimate"` | `INTEL_ESTIMATE` | 兵力与类型估计 |
| `"precise"` | `INTEL_PRECISE` | 精确位置与状态 |

**示例：**
```python
from wargame.api import INTEL_UNKNOWN, INTEL_ESTIMATE

level = api.get_cell_intel_level("red", "0,4")
if level == INTEL_UNKNOWN:
    print("需要侦察")
elif level in (INTEL_ESTIMATE, "precise"):
    print("可以精确打击")
```

---

### 得分点与回合

#### `api.get_score_points_config() -> Dict[str, int]`

返回得分点配置。

**返回：** `{cell_id: 分值, ...}`

**示例：**
```python
config = api.get_score_points_config()
print("得分点:")
for cell_id, points in config.items():
    print(f"  {cell_id}: {points} 分")
# 输出: 0,4: 10 分; 0,8: 8 分; 4,3: 2 分
```

---

#### `api.get_current_round() -> int`

返回当前回合号（从 0 开始）。

#### `api.get_max_rounds() -> int`

返回总回合数上限。

#### `api.advance_round()`

推进到下一回合。

**示例：**
```python
print(f"回合 {api.get_current_round()}/{api.get_max_rounds()}")
api.advance_round()
print(f"推进后: 回合 {api.get_current_round()}")
```

---

#### `api.get_attacker_score(side=None) -> int`

返回进攻方累计得分。

#### `api.is_cell_occupied_by_side(cell_id, side) -> bool`

判断某格是否被某阵营有效占领。

**有效占领条件：** 该格存在己方单位，且状态非 `retreating`, `destroyed`, `combat_incapable` 等

**示例：**
```python
if api.is_cell_occupied_by_side("0,4", "red"):
    print("红方已占领 0,4 得分点")
else:
    print("红方尚未占领 0,4")
```

---

#### `api.update_score_from_captured_points(round_num=None) -> int`

根据当前占领情况更新进攻方得分。仅对新攻占的得分点计分（不重复）。

**返回：** 本回合新增得分

**示例：**
```python
# 假设红方刚占领 0,4（10 分）
added = api.update_score_from_captured_points()
print(f"本回合新增: {added} 分")
print(f"累计得分: {api.get_attacker_score()} 分")
```

---

#### `api.check_victory(round_num=None) -> str`

检查胜负状态。

**返回值：**
| 返回值 | 说明 |
|--------|------|
| `"attacker_win"` | 进攻方达到胜利阈值 |
| `"defender_win"` | 回合用尽且进攻方未达阈值 |
| `"ongoing"` | 推演继续 |

**示例：**
```python
result = api.check_victory()
if result == "attacker_win":
    print("红方胜利！")
elif result == "defender_win":
    print("蓝方胜利！")
else:
    print("推演继续...")
```

---

## 模块级便捷函数

以下函数以 `session` 为第一参数，适用于不创建 `WargameAPI` 实例的场景。

| 函数 | 等价于 |
|------|--------|
| `get_visible_units(session, side, round_num)` | `api.get_visible_units(...)` |
| `get_unit_estimate(session, side, unit_id)` | `api.get_unit_estimate(...)` |
| `update_intel(session, recon_results, combat_results, round_num)` | `api.update_intel(...)` |
| `get_cell_intel_level(session, side, cell_id)` | `api.get_cell_intel_level(...)` |
| `get_score_points_config(session)` | `api.get_score_points_config()` |
| `get_current_round(session)` | `api.get_current_round()` |
| `get_max_rounds(session)` | `api.get_max_rounds()` |
| `get_attacker_score(session, side)` | `api.get_attacker_score(...)` |
| `is_cell_occupied_by_side(session, cell_id, side)` | `api.is_cell_occupied_by_side(...)` |
| `update_score_from_captured_points(session, round_num)` | `api.update_score_from_captured_points(...)` |
| `check_victory(session, round_num)` | `api.check_victory(...)` |

**示例：**
```python
from wargame.api import (
    create_session_from_battlefield,
    get_visible_units,
    check_victory,
)

session = create_session_from_battlefield(battlefield)
visible = get_visible_units(session, "red")
result = check_victory(session)
```

---

## 情报等级常量

```python
from wargame.api import (
    INTEL_UNKNOWN,      # "unknown" - 完全未知
    INTEL_SPECULATION,  # "speculation" - 存在性推测
    INTEL_APPROX_AREA,  # "approx_area" - 大致区域
    INTEL_ESTIMATE,     # "estimate" - 兵力与类型估计
    INTEL_PRECISE,      # "precise" - 精确位置与状态
)
```

---

## 完整推演流程示例

```python
import json
from wargame.api import WargameAPI, create_session_from_battlefield, resolve_engagement

# 1. 加载并创建会话
with open("battlefield_data.json", encoding="utf-8") as f:
    data = json.load(f)
session = create_session_from_battlefield(data)
api = WargameAPI(session)

# 2. 推演循环
while api.check_victory() == "ongoing":
    round_num = api.get_current_round()
    print(f"\n=== 回合 {round_num} ===")

    # 2.1 获取可见单位
    red_visible = api.get_visible_units("red")
    print(f"红方可见己方单位: {len(red_visible['own'])}")

    # 2.2 侦察更新
    api.update_intel(recon_results={"red": {"0,4", "0,5"}})

    # 2.3 执行攻击（示例）
    attackers = [u for u in red_visible["own"] if u.get("type") == "artillery"]
    if attackers and red_visible["enemy"]:
        target_cell = red_visible["enemy"][0].get("cell_id", "0,0")
        cell = session.cells.get(target_cell, {})
        defenders = cell.get("units", [])
        if defenders:
            results = resolve_engagement(attackers[:1], defenders[:1], cell, 5.0)
            print(f"交战结果: 损伤 {results[0]['damage']:.3f}")

    # 2.4 得分结算
    added = api.update_score_from_captured_points()
    print(f"本回合新增得分: {added}, 累计: {api.get_attacker_score()}")

    # 2.5 推进回合
    api.advance_round()

    # 演示限制：只跑 3 回合
    if round_num >= 2:
        break

# 3. 输出结果
print(f"\n最终结果: {api.check_victory()}")
```

---

## 附录：单位字典结构

```python
unit = {
    "name": "1-3坦克连",
    "party": "blue",              # 阵营
    "type": "tank",               # 兵种
    "level": "company",           # 编制
    "number": 12,                 # 数量
    "experience": 0.9,            # 经验 [0,1]
    "morale": 1.0,                # 士气 [0,1]
    "organization_level": 1.0,    # 组织度 [0,1]
    "supplies": 600,              # 补给
    "status": "ready_for_combat", # 状态
}
```

---

## 附录：格子字典结构

```python
cell = {
    "terrain": "hill",           # 地形
    "fortress_level": 0.3,       # 堡垒等级 [0,1]
    "logistics_level": 0.5,      # 后勤等级
    "transportation_level": 0.8, # 交通等级
    "score_point": True,         # 是否得分点
    "score_value": 10,           # 分值
    "units": [...],              # 单位列表
}
```
