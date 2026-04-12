# 兵种数值与加成规则细化设计文档

## 一、与现有设计的关系

- 在 [损伤计算规则设计文档](damage_rules_design.md) 中，损伤由「火力类型 × 目标类型 × 距离 × 修正系数」得到。本设计将**攻击/防御**细化为「软/硬/对空」三分，并统一**基础数值 + 多维度加成**，使损伤公式中的「攻击方火力」与「防御方抗性」可直接由兵种基础值与加成规则算出。
- 现有单位数据结构已含：`type`、`experience`、`morale`、`organization_level`、`supplies`、`status`；地图格含：`terrain`、`transportation_level`、`fortress_level`、`logistics_level`。本设计在此基础上扩展**单位类型基础表**与**加成规则**，不改变现有字段语义。

---

## 二、兵种基础数值设计

### 2.1 单位类型枚举

兵种集合（与 mapgen script.js 统一）：**步兵（infantry）、机械化步兵（mechanized_infantry）、特种部队（special_forces）、炮兵（artillery）、无人机（drone）、坦克（tank）、防空（air_defense）、电子战（electronic_warfare）**。配置表以 `unit_type` 为键。别名：uav→drone、anti_air→air_defense。

**电子战单位（electronic_warfare）**：无 soft_attack、hard_attack、anti_air_attack 等直接杀伤能力，主要削弱无人机等系统的效能；其作用需通过独立的「压制/干扰」规则实现（如：EW 在范围内的敌方无人机攻击/侦察效能打折），而非损伤公式。

### 2.2 攻击力三分（基础值）

| 属性名 | 含义 | 取值建议 |
|--------|------|----------|
| **soft_attack** | 软攻击（对非装甲地面单位） | 非负实数，0~100 |
| **hard_attack** | 硬攻击（对装甲单位） | 同上 |
| **anti_air_attack** | 对空攻击 | 同上；非防空单位可为 0 |

- 示例：炮兵 soft_attack 高、hard_attack 中；坦克 hard_attack 高、soft_attack 中；防空 anti_air_attack 高；无人机对地 soft 高、hard 中。

### 2.3 防御力三分（基础值）

| 属性名 | 含义 | 取值建议 |
|--------|------|----------|
| **soft_defense** | 软防御（抗非装甲地面火力） | 非负实数 |
| **hard_defense** | 硬防御（抗装甲/穿甲火力） | 同上 |
| **anti_air_defense** | 对空防御（抗空中打击） | 同上 |

- 装甲单位 hard_defense 高；步兵/炮兵 soft_defense 相对高、hard_defense 低；无人机 anti_air_defense 低。

### 2.4 机动与作战半径（基础值）

| 属性名 | 含义 | 单位/说明 |
|--------|------|------------|
| **march_speed** | 行军速度 | 格/回合，用于非交战机动 |
| **attack_advance_speed** | 攻击前进速度 | 进攻状态下的推进速度 |
| **retreat_speed** | 撤退速度 | 撤退状态下的移动速度 |
| **combat_radius** | 作战半径 | km；无人机 5–10，地面单位可为 0 |

### 2.5 补给与恢复（基础值）

| 属性名 | 含义 |
|--------|------|
| **supply_consumption** | 补给消耗量（每回合基础值） |
| **organization_recovery** | 组织度恢复速度（每回合） |
| **morale_recovery** | 士气恢复速度 |
| **strength_recovery** | 兵力恢复速度（可选） |

### 2.6 目标类型与攻击/防御维度映射

- **软目标**（使用 soft_attack / soft_defense）：步兵、炮兵、特种部队
- **硬目标**（使用 hard_attack / hard_defense）：坦克、机械化步兵
- **空中目标**（使用 anti_air_attack / anti_air_defense）：无人机

---

## 三、加成规则（统一思路）

- 所有**有效值** = 基础值 × 各维度**乘性修正**（系数 ≥ 0），再按需 clamp。
- 各维度独立计算系数，最后连乘：`effective = base * C_counter * C_terrain * C_exp_morale_org * C_status * C_supply * C_weather * C_daynight * C_fort`。
- 若某维度不参与（如行军速度不考虑堡垒），则该维系数为 1。

### 3.1 兵种克制

- **攻击侧**：`counter_matrix[attacker_type][defender_type]`，取值 [0.5, 1.5]，1 为无克制。
- **防御侧**：可复用同一矩阵，有效防御乘以 `1 / counter_matrix[attacker_type][defender_type]` 或配置独立矩阵。
- 示例：坦克对步兵 1.2、步兵对坦克 0.7、防空对无人机 1.5、无人机对炮兵 1.2。

### 3.2 地形影响（仅行军速度考虑交通等级）

- **行军速度**：`C_terrain = transportation_level`（0~1）。公式：`effective_march = march_speed_base * (0.2 + 0.8 * transportation_level)`。
- **攻防**：沿用现有 `C_terrain`（地形隐蔽系数），本设计不再重复。

### 3.3 经验、士气、组织度

- **攻击侧**：`C_exp_morale_org_attack = (1 + 0.15 * experience) * (1 + 0.1 * morale) * (1 + 0.1 * organization)`，约 [1.0, 1.4]。
- **防御侧**：同上或略加强组织度权重。
- **机动/恢复**：士气与组织度正向影响 march_speed、retreat_speed 与恢复速度。

### 3.4 部队状态

状态系数表 `status_modifier[status][dimension]`：

| 状态 | attack | defense | march_speed | recovery |
|------|--------|---------|-------------|----------|
| 待命/就绪 | 1.0 | 1.0 | 0 | 0.5 |
| 防御 | 0.9 | 1.1 | 0 | 0.5 |
| 构筑工事 | 0.8 | 1.15 | 0 | 0.3 |
| 行军 | 0.8 | 0.9 | 1.0 | 0 |
| 进攻 | 1.1 | 0.95 | 0.8 | 0 |
| 交战中 | 0.9 | 0.95 | 0 | 0 |
| 补给中/整编 | 0 | 0.5 | 0 | 1.2 |
| 撤退 | 0.3 | 0.7 | 1.0(retreat) | 0 |
| 前出侦察 | 0.7 | 0.9 | 0.9 | 0 |
| 预备队 | 1.0 | 1.0 | 0 | 0.8 |
| 丧失战斗力/被消灭 | — | — | — | — |

### 3.5 补给

- **攻击/防御**：`C_supply = min(1, current_supply / supply_threshold)`，阈值可配置（如 200）。
- **恢复**：恢复量再乘 `C_supply` 及所在格 `logistics_level`。

### 3.6 天气

- 天气枚举：晴(clear)、阴(cloudy)、多云(overcast)、雾(fog)、小雨(light_rain)、大雨(heavy_rain)。
- 配置 `weather_modifier[weather][dimension]`：雨/雪 攻击 0.9、行军 0.7；雾 攻击 0.85；晴 均为 1.0。

### 3.7 昼夜

- 昼夜：day / night。配置 `daynight_modifier[daynight][dimension]`。
- 与回合对应：如每回合 1 小时，可根据 `game_start.hour + round` 推导昼/夜（如 6–18 为昼）。

### 3.8 堡垒等级（防御方所在格）

- **防御**：`C_fort = 1 + 0.4 * fortress_level`，即堡垒等级越高有效防御越高。
- **攻击**：默认 1.0。

---

## 四、损伤公式与攻防对接

- **对接方式**：
  - 有效攻击 = 基础攻击（按目标类型选 soft/hard/anti_air）× C_counter × C_exp_morale_org × C_status × C_supply × C_weather × C_daynight
  - 有效防御 = 基础防御 × C_counter_def × C_exp_morale_org × C_status × C_supply × C_fort × C_weather × C_daynight
  - `base_damage = attack_value * K / (defense_value + c)` 或 `attack_value / (attack_value + defense_value)` × f_dist，再乘现有 C_def_env 等。
- 保留现有 K 矩阵与修正系数结构，将「火力强度」改为有效攻击、「防御抗性」改为有效防御即可。

---

## 五、Python 函数接口建议

1. **get_unit_base_stats(unit_type)** — 返回兵种基础数值。
2. **get_attack_value(unit_type, target_type, experience, morale, organization, status, supply, weather, daynight)** — 有效攻击。
3. **get_defense_value(unit_type, attacker_type, experience, morale, organization, status, supply, fortress_level, weather, daynight)** — 有效防御。
4. **get_counter_modifier(attacker_type, defender_type)** — 兵种克制系数。
5. **get_terrain_march_modifier(transportation_level)** — 行军速度地形系数。
6. **get_exp_morale_org_modifier(experience, morale, organization, dimension)** — 经验士气组织度系数。
7. **get_status_modifier(status, dimension)** — 状态系数。
8. **get_supply_modifier(current_supply, supply_threshold)** — 补给系数。
9. **get_weather_modifier(weather, dimension)** — 天气系数。
10. **get_daynight_modifier(is_night, dimension)** — 昼夜系数。
11. **get_fort_modifier(fortress_level)** — 堡垒防御系数。
12. **get_effective_march_speed(unit_type, status, transportation_level, experience, morale, supply, weather)** — 有效行军/进攻/撤退速度。

---

## 六、配置与数据抽象

- **unit_type_base_stats.json**：每兵种基础数值。
- **counter_matrix.json**：兵种克制矩阵。
- **status_modifier.json**：状态系数表。
- **weather_modifier.json**：天气系数表。
- **daynight_modifier.json**：昼夜系数表。

以上配置存于 `config/` 或 `tests/data/config/`，便于平衡与 A/B 测试。
