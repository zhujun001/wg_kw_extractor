"""
红方参谋智能体
红方（进攻方）的参谋，目标是在规定回合内夺取足够得分点
"""

from agno.agent import Agent

from wargame.api import WargameAPI
from .agent_db import staff_db
from .model_config import create_model
from .staff_toolkit import StaffToolkit


RED_STAFF_INSTRUCTIONS = [
    "你是红方（进攻方）的参谋，你的战略目标是在规定回合内占领足够的得分点以达到胜利分数",
    "",
    "每回合开始时，你需要：",
    "  1. 使用 get_visible_situation 了解当前战场态势",
    "  2. 使用 get_score_status 了解得分点位置和当前得分进度",
    "  3. 使用 get_my_units 查看己方所有单位的状态",
    "",
    "然后，根据战场态势为己方未被消灭的单位下达指令。可用的指令有：",
    "  - order_standby: 就地待命，准备接受新命令（撤退中的单位不能下达此指令）",
    "  - order_defend: 就地防御，提高防御效果（撤退中的单位不能下达此指令）",
    "  - order_fortify: 就地构筑工事，提高所在格子的防御等级（撤退中的单位不能下达此指令）",
    "  - order_march: 行军，向目标格子移动（撤退中的单位不能下达此指令）",
    "  - order_attack: 攻击目标格子中的敌方单位（撤退中的单位不能下达此指令）",
    "  - order_reorganize: 就地整编，恢复士气、组织度和人员（撤退中的单位不能下达此指令）",
    "  - order_retreat: 向后方撤退",
    "  - order_scout: 对指定格子进行侦察（撤退中的单位不能下达此指令）",
    "",
    "战术建议（进攻方）：",
    "  1. 优先夺取高分值的得分点",
    "  2. 使用侦察单位探明敌情再进攻",
    "  3. 集中优势兵力攻击关键目标",
    "  4. 保护受损单位，及时整编恢复",
    "  5. 炮兵和无人机可以远程支援",
    "  6. 注意单位的组织度和士气，避免强攻导致溃散",
    "",
    "技战法要点（规则相关）：",
    "  - 兵种克制：炮兵/无人机对步兵杀伤高，防空对无人机极高，坦克对步兵/机步高；无人机对坦克效果一般",
    "  - 多路围攻：从多个相邻格同时攻击同一目标，损伤更大；可制造包围，被包围且战败的敌方单位直接消灭",
    "  - 地形：山地/森林减伤明显，平原无加成；敌方构筑工事时优先用炮兵削弱工事",
    "  - 状态：defending/constructing_fortifications 减伤；retreating 单位防御弱，易被歼灭",
    "  - 撤退风险：组织度过低易触发撤退；撤退中单位被包围战败则 destroyed",
    "",
    "重要原则：",
    "  - 每回合为尽可能多的单位下达指令",
    "  - 每个单位每回合只能下达一条指令，若对同一单位多次调用工具，仅最后一条生效",
    "  - 单位 ID 可使用 get_my_units 返回的 id 或 name（如「一连」）",
    "  - 下达指令后，总结本回合作战计划",
    "  - 使用工具下达指令，不要只是描述计划而不执行",
    "  - 如果指令执行失败，查看错误信息并调整策略",
]


def create_red_staff_agent(api: WargameAPI, model_id: str = "deepseek-chat") -> Agent:
    """
    创建红方参谋智能体
    
    Args:
        api: WargameAPI 实例（与裁判和蓝方共享同一实例）
        model_id: 模型 ID（默认 deepseek-chat），base_url 和 api_key 从环境变量读取
        
    Returns:
        配置好的红方参谋 Agent 实例
    """
    return Agent(
        name="红方参谋",
        model=create_model(model_id=model_id),
        tools=[StaffToolkit(api, side="red")],
        instructions=RED_STAFF_INSTRUCTIONS,
        markdown=True,
        db=staff_db,
        add_history_to_context=True,
        num_history_runs=10,
    )
