"""
兵棋推演智能体模块

包含：
- RefereeToolkit: 裁判工具集
- StaffToolkit: 参谋工具集
- create_referee_agent: 创建裁判智能体
- create_red_staff_agent: 创建红方参谋智能体
- create_blue_staff_agent: 创建蓝方参谋智能体
- WargameOrchestrator: 推演编排器
"""

from .referee_toolkit import RefereeToolkit
from .staff_toolkit import StaffToolkit
from .referee_agent import create_referee_agent
from .red_staff_agent import create_red_staff_agent
from .blue_staff_agent import create_blue_staff_agent
from .wargame_orchestrator import WargameOrchestrator
from .content_extraction_agent import (
    create_content_extraction_agent,
    extract_content,
    persist_graph_for_content_file,
    relations_to_triples,
)

__all__ = [
    "RefereeToolkit",
    "StaffToolkit",
    "create_referee_agent",
    "create_red_staff_agent",
    "create_blue_staff_agent",
    "create_content_extraction_agent",
    "extract_content",
    "persist_graph_for_content_file",
    "relations_to_triples",
    "WargameOrchestrator",
]
