"""
智能体模型配置
从环境变量读取 base_url 和 api_key，创建 OpenAILike 模型
"""

import os
from typing import Optional

from agno.models.openai import OpenAILike


def create_model(
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> OpenAILike:
    """
    创建 OpenAILike 模型实例
    
    优先使用传入参数，否则从环境变量读取：
    - OPENAI_API_KEY
    - OPENAI_BASE_URL
    
    Args:
        model_id: 模型 ID（默认 deepseek-chat）
        api_key: API 密钥，不传则从 OPENAI_API_KEY 读取
        base_url: API 基础 URL，不传则从 OPENAI_BASE_URL 读取
        
    Returns:
        配置好的 OpenAILike 实例
    """
    model = model_id if model_id is not None else os.environ.get("MODEL", "")
    key = api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")
    url = base_url if base_url is not None else os.environ.get("OPENAI_BASE_URL")
    
    kwargs = {"id": model}
    if key:
        kwargs["api_key"] = key
    if url:
        kwargs["base_url"] = url
    
    return OpenAILike(**kwargs)
