# Centurion Django Project

一个基于Django 6.0.1的现代化Web应用程序，专注于兵棋推演和军事战术分析。

## 主要功能

### 🎮 兵棋推演系统
- **多兵种支持**: 步兵、机枪、火炮、装甲车、坦克、防空武器、攻击机、轰炸机、无人机
- **地形天气影响**: 8种地形 × 9种天气的复合影响系统
- **智能体AI**: 基于Agno框架的多智能体协作系统
- **实时推演**: 支持回合制和实时推演模式
- **数据驱动**: 完整的军事数据和规则知识库

### 🧠 AI智能体系统
- **单智能体**: 支持研究、分析、写作等专门智能体
- **多智能体团队**: 协作型智能体团队
- **工作流编排**: 自动化的多步骤处理流程
- **知识集成**: 向量数据库和知识检索
- **自适应学习**: 自我改进和经验积累

### 📊 军事知识库
- **单位数据**: 23种军事单位的详细属性
- **地形效果**: 8种地形的详细影响加成
- **天气影响**: 9种天气条件的作战效果
- **战斗规则**: 完整的战斗计算和胜负判定
- **使用指南**: 详细的API文档和使用示例

## 快速开始

### 后端服务器

```bash
# 安装依赖
pip install -r requirements.txt

# 运行数据库迁移
python manage.py migrate

# 启动开发服务器
python manage.py runserver
```

### 前端

```bash
# 安装依赖
cd frontend
npm install
npm run dev
```

## 项目结构

```
centurion/
├── centurion/          # Django项目设置
│   ├── __init__.py
│   ├── settings.py      # 主配置文件
│   ├── urls.py          # URL路由配置
│   ├── wsgi.py          # WSGI配置
│   └── asgi.py          # ASGI配置
├── apps/               # 自定义Django应用
│   └── home/           # 示例应用
├── agents/              # 兵棋推演智能体
│   ├── wargame_agent.py      # 兵棋推演智能体主类
│   └── simple_wargame_agent.py # 简化版兵棋智能体
├── knowdges/             # 军事知识和规则库
│   ├── military_units_data.md  # 兵种数据文档
│   ├── terrain_weather_effects.md # 地形天气效果
│   ├── combat_calculation_rules.md # 战斗计算规则
│   ├── usage_guide.md       # 使用指南
│   ├── military_data_loader.py # 数据加载模块
│   └── README.md           # 知识库说明
├── tests/               # 测试文件
│   └── data/              # 测试数据
│       ├── battle_1.txt           # 原始战场描述
│       └── battle_1_structured.json # 结构化战场数据
├── skills/              # Agno多智能体开发技能
│   ├── agno_multi_agent_skills.py # 多智能体开发模块
│   └── README.md              # 技能使用指南
├── AGENTS.md           # 智能体开发指南
├── static/             # 静态文件
├── templates/          # HTML模板
├── locale/             # 翻译文件
├── docs/               # 项目文档
├── scripts/            # 实用脚本
└── manage.py           # Django管理脚本
```

## 技术栈

### 后端
- **框架**: Django 6.0.1
- **数据库**: SQLite（开发），支持PostgreSQL/MySQL
- **AI框架**: Agno 2.4.2
- **向量数据库**: LanceDB 0.27.0
- **语言模型**: OpenAI GPT系列
- **API框架**: Django REST Framework 3.15.0

### 开发工具
- **代码质量**: Black, isort, flake8, mypy
- **测试**: Django测试框架
- **文档**: Markdown
- **版本控制**: Git

## 使用指南

### 快速推演

```python
from agents.simple_wargame_agent import SimpleWargameAgent

# 创建兵棋推演智能体
agent = SimpleWargameAgent()

# 加载战场数据
agent.load_data('tests/data/battle_1_structured.json')

# 生成分析报告
report = agent.generate_full_report()
print(report)
```

### 多智能体开发

```python
from skills.agno_multi_agent_skills import *

# 创建研究团队
research_team = create_research_team()

# 创建自动化工作流
workflow = create_research_workflow()

# 运行智能体分析
result = research_team.run("分析当前战场态势")
```

## API文档

### 兵棋推演接口
- `GET /api/battlefield/` - 获取战场信息
- `POST /api/simulate/` - 运行推演模拟
- `GET /api/analysis/` - 获取战术分析
- `POST /api/recommend/` - 获取策略建议

### 军事数据接口
- `GET /api/units/` - 获取单位数据
- `GET /api/terrain/` - 获取地形效果
- `GET /api/weather/` - 获取天气影响
- `POST /api/calculate/` - 计算战斗效能

## 开发指南

### 添加新智能体
1. 在`agents/`目录创建新文件
2. 继承或参考现有智能体类
3. 实现所需的分析和决策方法
4. 添加相应的测试用例

### 扩展军事知识库
1. 在`knowdges/`目录添加新文档
2. 更新数据加载模块
3. 添加相应的测试数据
4. 更新AGENTS.md文档

## 测试

### 运行测试

```bash
# 运行所有测试
python manage.py test

# 运行特定应用测试
python manage.py test apps

# 运行特定测试类
python manage.py test apps.tests.TestModel

# 运行特定测试方法
python manage.py test apps.tests.TestModel.test_method
```

### 测试智能体功能

```bash
# 测试数据加载器
python tests/battle_data_loader.py

# 测试简化智能体
python agents/simple_wargame_agent.py

# 测试军事数据模块
python -c "from knowdges.military_data_simple import test_military_data; test_military_data()"
```

## 配置说明

### 环境变量

将.env.example拷贝为.env，填入你所用的大模型MODEL,OPENAI_API_KEY和OPENAI_BASE_URL

### 数据库配置

项目支持多种数据库：
- SQLite（默认，适合开发）
- PostgreSQL（推荐生产环境）
- MySQL（备选方案）

## 部署

### 开发环境

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

### 生产环境

```bash
# 设置环境变量
export DEBUG=False
export DATABASE_URL=postgresql://user:password@host:port/dbname

# 安装生产依赖
pip install -r requirements.txt

# 收集静态文件
python manage.py collectstatic --noinput

# 运行生产服务器
gunicorn centurion.wsgi:application
```

## 更新日志

### v1.0.0 (2026-02-01)
- 初始版本发布
- 基础Django项目结构
- 兵棋推演智能体系统
- 军事知识库
- Agno多智能体技能

### 计划功能
- [ ] Web前端界面
- [ ] 实时多人推演
- [ ] 3D战场可视化
- [ ] 更多地形类型
- [ ] AI模型训练

## 文档

## 文档

## 文档

详细文档请参考各子目录：
- [docs/](docs/) - 项目文档
- [knowdges/](knowdges/) - 军事知识库文档
- [agents/](agents/) - 智能体代码文档
- [skills/](skills/) - Agno技能文档

## 项目主页

https://github.com/centurion/centurion

## 许可证

MIT License

---

**注意**: 本项目为技术演示和教学用途，所有军事数据仅供参考，不涉及真实军事信息。
