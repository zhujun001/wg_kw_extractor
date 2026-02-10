# Agno Multi-Agent Development Skills

这是一个专门为agno框架设计的多智体开发技能库，提供了完整的智能体创建、团队协作、工作流编排和知识集成的工具和模式。

## 功能特性

### 🤖 核心智能体工厂
- **研究智能体**: 具备网页搜索和信息分析能力
- **知识智能体**: 集成向量知识库的智能问答
- **写作智能体**: 专门的内容创作专家
- **分析师智能体**: 数据分析和洞察提取
- **技术智能体**: 技术支持和问题解决

### 👥 多智能体团队
- **研究团队**: 研究员+分析师+写作专家的组合
- **客服团队**: 前台+技术支持的分层服务体系
- **开发团队**: 开发者+代码审查的质量保证团队

### 🔄 工作流编排
- **研究工作流**: 自动化的多步骤研究分析流程
- **内容管道**: 从输入验证到质量检查的内容生产线
- **自适应流程**: 根据反馈调整的智能工作流

### 🧠 知识集成
- **向量知识库**: 基于LanceDB的语义搜索
- **混合搜索**: 结合关键词和语义搜索
- **知识增强**: 为智能体提供领域专业知识

## 快速开始

### 安装依赖
```bash
pip install agno>=2.4.2
pip install openai>=2.15.0
pip install lancedb>=0.27.0
pip install duckduckgo-search
```

### 基础使用

```python
from skills.agno_multi_agent_skills import *

# 1. 创建研究智能体
agent = create_research_agent()
result = agent.run("研究最新的人工智能趋势")

# 2. 创建研究团队
team = create_research_team()
result = team.run("研究和撰写关于可持续能源的报告")

# 3. 创建自动化工作流
workflow = create_research_workflow()
result = workflow.run("创建电动汽车市场分析报告")

# 4. 设置知识库智能体
knowledge = setup_vector_knowledge_base("./docs/")
agent = create_enhanced_knowledge_agent(knowledge)
result = agent.run("我们的产品有什么特点？")
```

### 高级用法

```python
# 自适应智能体
adaptive_agent = create_adaptive_agent(knowledge)
result = adaptive_agent.run("分析这个复杂问题并制定解决方案")

# 自我改进智能体
self_improving_agent = create_self_improving_agent()
result = self_improving_agent.run("帮我优化这个工作流程")

# 测试智能体性能
test_cases = create_test_suite()
results = test_agent_capabilities(agent, test_cases)
```

## 集成模板

### Django集成
```python
# 在Django视图中使用智能体
from skills.agno_multi_agent_skills import django_integration_template

# 直接使用提供的模板代码
agent_code = django_integration_template()
```

### FastAPI集成
```python
# 在FastAPI应用中集成智能体API
from skills.agno_multi_agent_skills import fastapi_integration_template

# 获取完整的API端点模板
api_code = fastapi_integration_template()
```

## 最佳实践

### 智能体设计原则
1. **单一职责**: 每个智能体应有明确的专业领域
2. **清晰指令**: 使用具体的角色定义和任务描述
3. **合适工具**: 为智能体配备相关领域的专业工具
4. **内存管理**: 在需要对话连续性时启用内存
5. **知识集成**: 使用向量数据库存储领域知识

### 团队协作指南
1. **明确领导**: 定义清晰的层级或协调模式
2. **角色清晰**: 确保每个成员了解自己的职责
3. **通信协议**: 建立清晰的沟通模式
4. **质量保证**: 包含审查和验证步骤

### 工作流设计原则
1. **顺序逻辑**: 设计清晰的逻辑步骤序列
2. **并行处理**: 在可能时使用并行执行
3. **错误恢复**: 包含错误处理和重试机制
4. **质量门**: 在步骤间添加验证和质量检查

## 运行示例

```bash
# 运行内置演示
python skills/agno_multi_agent_skills.py

# 输出将包括:
# 1. 单一智能体研究示例
# 2. 团队协作示例  
# 3. 工作流自动化示例
# 4. 智能体测试示例
```

## 配置选项

### 模型选择
- `gpt-4`: 最强推理能力
- `gpt-4-turbo`: 平衡性能和速度
- `gpt-3.5-turbo`: 快速响应

### 知识库设置
- 支持本地文档加载
- 支持URL内容抓取
- 混合搜索模式（语义+关键词）
- 自动嵌入和索引

### 存储选项
- SQLite: 本地轻量级存储
- PostgreSQL: 生产级数据库
- LanceDB: 向量数据库

## 故障排除

### 常见问题
1. **导入错误**: 确保安装了正确的agno版本
2. **API密钥**: 设置OPENAI_API_KEY环境变量
3. **知识库**: 检查文档路径和权限
4. **工作流**: 验证每个步骤的智能体配置

### 调试模式
```python
# 启用调试查看详细日志
team = create_research_team()
team.debug_mode = True  # 显示团队协作过程
```

## 扩展开发

### 添加新的智能体类型
```python
def create_custom_agent(model_id="gpt-4"):
    return Agent(
        name="Custom Agent",
        model=OpenAIChat(id=model_id),
        role="你的自定义角色描述",
        instructions=["你的自定义指令"],
        tools=[你的自定义工具]
    )
```

### 创建自定义工作流
```python
def create_custom_workflow():
    return Workflow(
        name="Custom Workflow",
        steps=[
            Step(name="step1", agent=agent1),
            Step(name="step2", agent=agent2),
            # 添加更多步骤...
        ]
    )
```

## 贡献指南

欢迎提交新的智能体模式、团队配置和工作流模板！请确保：
- 代码符合PEP 8规范
- 包含完整的文档字符串
- 提供使用示例
- 通过测试验证

## 许可证

MIT License - 可自由用于商业和个人项目。