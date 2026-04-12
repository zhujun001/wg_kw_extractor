"""
操作总结智能体
将人类玩家提交的兵棋推演指令 JSON 转为自然语言 Markdown 总结
"""

import json
from typing import Any, Dict, List

from agno.agent import Agent

from .model_config import create_model


ORDER_SUMMARY_INSTRUCTIONS = [
    "你是兵棋推演的操作总结助手。",
    "你的任务是将玩家提交的指令 JSON 用自然语言总结，说明各方单位执行了哪些操作。",
    "操作类型包括：待命(order_standby)、防御(order_defend)、构筑工事(order_fortify)、",
    "行军(order_march)、攻击(order_attack)、整编(order_reorganize)、撤退(order_retreat)、侦察(order_scout) 等。",
    "对于行军和攻击，需说明目标位置（target_cell）。",
    "以 Markdown 格式输出，使用列表或段落清晰呈现。",
    "输入格式：{ \"side\": \"red\"|\"blue\", \"orders\": [{ command_type, unit_id, target_cell?, ... }] }",
]


def create_order_summary_agent(model_id: str = "deepseek-chat") -> Agent:
    """
    创建操作总结智能体（无工具，轻量）

    Args:
        model_id: 模型 ID

    Returns:
        配置好的 Agent 实例
    """
    return Agent(
        name="操作总结",
        model=create_model(model_id=model_id),
        tools=[],
        instructions=ORDER_SUMMARY_INSTRUCTIONS,
        markdown=True,
    )


def summarize_orders(side: str, orders: List[Dict[str, Any]], model_id: str = "deepseek-chat") -> str:
    """
    将人类指令转为自然语言总结

    Args:
        side: "red" 或 "blue"
        orders: 指令列表
        model_id: 模型 ID

    Returns:
        Markdown 格式的总结文本
    """
    payload = {"side": side, "orders": orders}
    prompt = f"请将以下兵棋推演指令用自然语言总结，说明各方单位执行了哪些操作（待命、行军、攻击等）及目标位置，以 Markdown 格式输出。\n\n```json\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n```"
    agent = create_order_summary_agent(model_id=model_id)
    result = agent.run(prompt)
    if hasattr(result, "content") and result.content is not None:
        return str(result.content)
    return str(result)
