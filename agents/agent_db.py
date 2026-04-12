"""
智能体会话存储配置
使用 SqliteDb 为红蓝参谋智能体提供跨回合的会话历史（memory）
"""

from pathlib import Path

from agno.db.sqlite import SqliteDb

# 数据库文件放在项目根目录下的 data 目录
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DATA_DIR.mkdir(exist_ok=True)
_DB_FILE = _DATA_DIR / "staff_agents.db"

# 共享的 SqliteDb 实例，供红蓝参谋智能体使用
# 用于存储会话历史和用户记忆
staff_db: SqliteDb = SqliteDb(db_file=str(_DB_FILE))
