# 兵棋推演智能体系统使用指南

## 概述

本系统使用 Agno 框架构建了一个完整的兵棋推演智能体系统，包含三个智能体：

- **裁判 Agent**：拥有全局视角，负责战斗结算、得分更新和胜负判定
- **红方参谋 Agent**：红方（进攻方）的参谋，目标是在规定回合内夺取足够得分点
- **蓝方参谋 Agent**：蓝方（防御方）的参谋，目标是守住得分点直到回合结束

## 架构设计

### 系统分层

```
┌─────────────────────────────────────────┐
│          智能体层 (Agents)               │
│  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │  裁判    │  │ 红方参谋  │  │蓝方参谋│ │
│  └──────────┘  └──────────┘  └────────┘ │
└─────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────┐
│          工具层 (Toolkits)               │
│  ┌──────────────┐  ┌──────────────────┐ │
│  │RefereeToolkit│  │  StaffToolkit    │ │
│  └──────────────┘  └──────────────────┘ │
└─────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────┐
│          API 层 (WargameAPI)             │
│  ┌──────────┐  ┌──────────────────────┐ │
│  │指令系统  │  │  查询接口            │ │
│  └──────────┘  └──────────────────────┘ │
└─────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────┐
│        状态层 (WargameSession)           │
│  战场状态、单位数据、得分、回合          │
└─────────────────────────────────────────┘
```

### 核心组件

#### 1. WargameSession（状态层）

管理推演的核心状态：
- 地图网格和地形
- 单位位置和状态
- 得分点配置
- 当前回合数
- 战场迷雾（各阵营的情报视图）

#### 2. WargameAPI（API 层）

提供统一的接口供智能体调用：
- **指令接口**：`execute_command()` 执行 8 种参谋指令
- **查询接口**：`get_unit_info()`, `get_cell_info()` 等
- **情报接口**：`get_visible_units()` 获取可见单位（考虑战场迷雾）
- **得分接口**：`update_score_from_captured_points()`, `check_victory()` 等

#### 3. Toolkits（工具层）

##### RefereeToolkit（裁判工具集）

提供全局视角的工具：
- `get_battlefield_status()` - 获取完整战场态势
- `resolve_round_combat()` - 计算战斗损伤
- `update_scores()` - 更新得分
- `check_victory_condition()` - 检查胜负
- `advance_to_next_round()` - 推进回合

##### StaffToolkit（参谋工具集）

提供己方视角的工具：
- `get_visible_situation()` - 获取可见态势（受战场迷雾影响）
- `get_my_units()` - 获取己方单位列表
- `get_score_status()` - 获取得分点信息
- `order_*()` - 8 种参谋指令（待命、防御、构筑工事、行军、攻击、整编、撤退、侦察）

#### 4. Agents（智能体层）

三个智能体使用 OpenAI GPT 模型，通过工具与战场交互。

## 参谋指令系统

### 8 种指令详解

#### 1. 就地待命 (order_standby)

**用途**：使单位进入待命状态，准备接受新命令

**参数**：
- `unit_id`: 己方单位 ID

**前置条件**：
- 单位状态不能是 `destroyed` 或 `retreating`

**效果**：
- 单位状态变为 `ready_for_combat`

**使用示例**：
```python
# 通过参谋工具
result = staff_toolkit.order_standby("red_infantry_1")

# 通过 API
result = api.execute_command("red", "standby", "red_infantry_1")
```

#### 2. 就地防御 (order_defend)

**用途**：使单位进入防御状态，提高防御效果

**参数**：
- `unit_id`: 己方单位 ID

**前置条件**：
- 单位状态不能是 `destroyed` 或 `retreating`

**效果**：
- 单位状态变为 `defending`
- 防御时损伤减少（通过 status_modifier 实现）

**使用示例**：
```python
result = staff_toolkit.order_defend("blue_infantry_2")
```

#### 3. 就地构筑工事 (order_fortify)

**用途**：使单位开始构筑工事，提高所在格子的防御等级

**参数**：
- `unit_id`: 己方单位 ID

**前置条件**：
- 单位状态不能是 `destroyed` 或 `retreating`

**效果**：
- 所在格子的 `fortress_level` 提升 0.1（最大 1.0）
- 单位状态变为 `constructing_fortifications`

**使用示例**：
```python
result = staff_toolkit.order_fortify("blue_infantry_3")
```

#### 4. 行军 (order_march)

**用途**：命令单位向目标格子移动

**参数**：
- `unit_id`: 己方单位 ID
- `target_cell`: 目标格子 ID（格式 "row,col"，如 "3,5"）
- `waypoints`:途径格子 ID （格式 ["row1,col", "row2,col2", ...]）

**前置条件**：
- 单位状态不能是 `destroyed` 或 `retreating`

**约束**：
- 无法穿越敌方占据的格子

**效果**：
- 单位状态变为 `marching`
- 设置行军目标

**使用示例**：
```python
result = staff_toolkit.order_march("red_tank_1", "5,7", ["3,7","4,7"])
```

#### 5. 攻击 (order_attack)

**用途**：命令单位攻击目标格子中的敌方单位

**参数**：
- `unit_id`: 己方单位 ID
- `target_cell`: 目标格子 ID（格式 "row,col"）

**前置条件**：
- 单位状态不能是 `destroyed` 或 `retreating`

**约束**：
- 距离不能超过单位的作战半径
- 不能攻击只有己方单位的格子

**效果**：
- 单位状态变为 `attacking`
- 设置攻击目标
- 在回合结算时计算损伤

**使用示例**：
```python
result = staff_toolkit.order_attack("red_artillery_1", "6,8")
```

#### 6. 就地整编 (order_reorganize)

**用途**：使单位进行整编，恢复士气、组织度和人员数量

**参数**：
- `unit_id`: 己方单位 ID

**前置条件**：
- 单位状态不能是 `retreating` 或 `destroyed`

**效果**：
- 士气恢复 0.1
- 组织度恢复 0.1
- 人员数量恢复 5%
- 单位状态变为 `reorganizing`

**使用示例**：
```python
result = staff_toolkit.order_reorganize("red_infantry_2")
```

#### 7. 撤退 (order_retreat)

**用途**：命令单位向后方格子撤退

**参数**：
- `unit_id`: 己方单位 ID
- `target_cell`: 撤退目的地格子 ID （撤退的目的地只能是当前格子的相邻格子，包括对角相邻的格子）

**前置条件**：
- 单位状态不能是 `destroyed`

**约束**：
- 撤退目的地不能被敌方占据

**效果**：
- 单位状态变为 `retreating`
- 设置撤退目标

**使用示例**：
```python
result = staff_toolkit.order_retreat("blue_infantry_4", "2,3")
```

#### 8. 前出侦察 (order_scout)

**用途**：命令单位对指定格子进行侦察，提高敌情收集效率

**参数**：
- `unit_id`: 己方单位 ID
- `target_cells`: 目标格子列表，多个格子用分号分隔（如 "3,5;4,5;5,5"）

**前置条件**：
- 单位状态不能是 `destroyed` 或 `retreating`

**约束**：
- 非无人机单位只能侦察相邻的格子

**效果**：
- 对目标格子的情报等级提升
- 单位状态变为 `advance_scouting`

**使用示例**：
```python
result = staff_toolkit.order_scout("red_drone_1", "7,8;7,9;8,8")
```

## 推演流程

### 完整回合流程

每个回合按以下顺序执行：

```
1. 裁判总结战场态势
   ↓
2. 红方参谋下达指令
   ↓
3. 蓝方参谋下达指令
   ↓
4. 裁判计算战斗结果
   ↓
5. 裁判更新得分
   ↓
6. 裁判检查胜负条件
   ↓
7. 如果推演继续，推进到下一回合
```

### 环境变量配置

程序启动时会通过 `dotenv` 载入 `.env` 文件中的环境变量，需配置：

- `OPENAI_API_KEY`: API 密钥
- `OPENAI_BASE_URL`: API 基础 URL（如 DeepSeek: https://api.deepseek.com）

### 使用 WargameOrchestrator

最简单的方式是使用推演编排器：

```python
from dotenv import load_dotenv
load_dotenv()  # 若在 run_wargame.py 中已加载可省略

from agents.wargame_orchestrator import WargameOrchestrator

# 创建编排器（model_id 默认 deepseek-chat）
orchestrator = WargameOrchestrator(
    battlefield_path="tests/data/battlefield_data.json",
    model_id="deepseek-chat",
    verbose=True
)

# 运行推演（最多 5 回合）
result = orchestrator.run_simulation(max_rounds=5)

# 保存历史记录
orchestrator.save_history("wargame_history.json")
```

### 使用启动脚本

```bash
# 基本使用
python run_wargame.py

# 指定回合数
python run_wargame.py --rounds 10

# 使用不同模型
python run_wargame.py --model deepseek-chat

# 指定战场数据
python run_wargame.py --battlefield path/to/battlefield.json

# 安静模式
python run_wargame.py --quiet
```

## 战场迷雾机制

### 信息可见性

系统实现了真实的战场迷雾：

#### 对敌方单位
- **完全未知**：未侦察的区域
- **存在性推测**：可能有敌情
- **大致区域**：知道敌军在某个区域
- **兵力与类型估计**：通过侦察或交战获得
- **精确位置与状态**：通常无法获得（除非直接交战）

#### 对己方单位
- **待命/防御/行军**等状态：精确掌握
- **交战中/撤退中**：存在延迟与误差

### 情报更新

情报通过以下方式更新：

1. **前出侦察**：使用 `order_scout` 指令
2. **战斗接触**：攻击或被攻击时
3. **情报衰减**：旧情报随时间降低可信度

## 胜负条件

### 进攻方（红方）胜利

在总回合数限制内，累计得分达到或超过胜利阈值。

### 防御方（蓝方）胜利

- 达到总回合数上限时，进攻方得分未达到胜利阈值
- 或进攻方所有单位丧失战斗力

### 得分机制

- 地图上有标记的得分点
- 进攻方占领得分点后获得相应分数
- 同一得分点只计一次分

## 示例输出

### 裁判战场态势总结

```json
{
  "current_round": 1,
  "max_rounds": 72,
  "attacker_score": 0,
  "victory_threshold": 20,
  "victory_status": "ongoing",
  "red_units": {
    "total": 8,
    "by_status": {
      "ready_for_combat": 6,
      "defending": 2
    }
  },
  "blue_units": {
    "total": 7,
    "by_status": {
      "defending": 5,
      "ready_for_combat": 2
    }
  },
  "score_points": {
    "total": 3,
    "captured": 0,
    "captured_ids": [],
    "config": {
      "0,4": 10,
      "0,8": 8,
      "4,3": 2
    }
  }
}
```

### 参谋可见态势

```json
{
  "current_round": 1,
  "max_rounds": 72,
  "side": "red",
  "own_units": [
    {
      "id": "red_infantry_1",
      "name": "红方步兵1营",
      "type": "infantry",
      "status": "ready_for_combat",
      "cell_id": "1,2",
      "organization": 0.9,
      "morale": 0.85,
      "number": 500
    }
  ],
  "enemy_units": [
    {
      "cell_id": "5,6",
      "intel_level": "INTEL_ESTIMATE",
      "estimated_type": "infantry",
      "estimated_strength": "battalion"
    }
  ]
}
```

### 指令执行结果

```json
{
  "success": true,
  "message": "单位 red_artillery_1 开始攻击格子 6,8（距离 5 格）",
  "unit_id": "red_artillery_1",
  "old_status": "ready_for_combat",
  "new_status": "attacking",
  "effects": {
    "from_cell": "3,4",
    "target_cell": "6,8",
    "distance": 5,
    "combat_radius": 7.5
  }
}
```

## 开发与扩展

### 添加新指令

1. 在 `wargame/commands.py` 中实现指令函数
2. 在 `COMMAND_MAP` 中注册
3. 在 `StaffToolkit` 中添加对应的工具方法
4. 编写测试用例

### 自定义智能体行为

修改智能体的 `instructions` 列表来调整行为：

```python
from agents.model_config import create_model

custom_instructions = [
    "你是红方参谋",
    "优先使用炮兵进行远程打击",
    "保持侦察单位的前出",
    # ... 更多指令
]

agent = Agent(
    name="红方参谋",
    model=create_model(model_id="deepseek-chat"),  # base_url 和 api_key 从环境变量读取
    tools=[StaffToolkit(api, side="red")],
    instructions=custom_instructions,
    markdown=True,
)
```

### 调整战场参数

修改 `battlefield_data.json` 中的配置：

```json
{
  "total_turns": 72,
  "attacker_win_score_threshold": 20,
  "grid": [...],
  "score_points": [...]
}
```

## 测试

### 运行单元测试

```bash
# 测试指令系统
python -m unittest tests.test_commands

# 测试智能体集成
python -m unittest tests.test_agents

# 运行所有测试
python -m unittest discover tests
```

### 测试覆盖

- **指令测试**：验证所有 8 种指令的前置条件、效果和约束
- **工具集测试**：验证裁判和参谋工具的基本功能
- **API 测试**：验证扩展的查询和指令接口
- **集成测试**：验证智能体与战场的交互

## 常见问题

### Q: 如何调整智能体的决策质量？

A: 可以通过以下方式：
1. 使用更强大的模型（如 deepseek-chat、gpt-4-turbo）
2. 优化 instructions 提示词
3. 调整工具返回的信息详细程度

### Q: 如何处理智能体决策错误？

A: 系统已内置错误处理：
- 指令前置条件验证
- 约束检查（距离、占领情况等）
- 返回详细的错误信息供智能体调整

### Q: 如何加速推演？

A: 可以：
1. 使用更快的模型（如 gpt-3.5-turbo）
2. 减少每回合的单位数量
3. 限制最大回合数

### Q: 如何保存和回放推演？

A: 推演历史自动保存到 `wargame_history.json`，包含每个回合的详细记录。

## 参考资料

- [Agno 框架文档](https://docs.agno.com)
- [损伤计算规则设计文档](damage_rules_design.md)
- [Wargame API 参考](wargame_api_reference.md)
- [基本技战法参考](tactics_reference.md)（红蓝双方参谋战术要点）
- [项目 AGENTS.md](../AGENTS.md)

## 贡献

欢迎贡献代码和改进建议！请遵循项目的代码风格和测试要求。
