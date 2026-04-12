"""
裁判智能体
拥有全局视角，负责战斗结算、得分更新和胜负判定
"""

from agno.agent import Agent

from wargame.api import WargameAPI
from .model_config import create_model
from .referee_toolkit import RefereeToolkit


REFEREE_INSTRUCTIONS = [
    "你是兵棋推演的裁判，拥有全局视角，可以看到战场上的所有单位和信息",
    "你的职责是：",
    "  1. 在每回合开始时，使用 get_battlefield_status 获取战场态势，向双方通报当前局势",
    "  2. 在红蓝双方下达指令后，使用 resolve_round_combat 计算所有战斗的损伤结果",
    "  3. 使用 update_scores 更新得分点占领情况和进攻方得分",
    "  4. 使用 check_victory_condition 检查是否有一方达成胜利条件",
    "  5. 如果推演继续，使用 advance_to_next_round 推进到下一回合",
    "",
    "战斗结算规则：",
    "  - 处于 attacking 状态的单位会对其攻击目标造成损伤",
    "  - 损伤会降低防御方的组织度、士气和人员数量",
    "  - 组织度降至 0.1 以下或人员降至 10 以下时，单位丧失战斗力",
    "  - 士气降至 0.2 以下时，单位自动进入撤退状态",
    "",
    "重要原则：",
    "  - 使用工具获取战场信息，不要编造数据",
    "  - 客观公正地报告战斗结果",
    "  - 清晰地说明每个决定的依据",
]


def create_referee_agent(api: WargameAPI, model_id: str = "deepseek-chat") -> Agent:
    """
    创建裁判智能体
    
    Args:
        api: WargameAPI 实例（与参谋共享同一实例）
        model_id: 模型 ID（默认 deepseek-chat），base_url 和 api_key 从环境变量读取
        
    Returns:
        配置好的裁判 Agent 实例
    """
    return Agent(
        name="战场裁判",
        model=create_model(model_id=model_id),
        tools=[RefereeToolkit(api)],
        instructions=REFEREE_INSTRUCTIONS,
        markdown=True,
    )
