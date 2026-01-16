"""数据库模型定义。

使用 SQLModel 定义 SQLite 表结构，大量使用 JSON 字段保持灵活性。
"""

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class AssetTable(SQLModel, table=True):
    """资产数据表 - 存储所有资产的状态和元数据。"""

    __tablename__ = "assets"

    # 1. 身份区
    id: str = Field(primary_key=True)  # 对应 asset_name/id
    dev_name: Optional[str] = None  # 开发者/负责人名称
    category: str = "Content"  # Content / Feature
    sub_type: str = "Unsorted"  # Monster / System

    # 2. 状态区
    lifecycle: str = "Maint"  # Dev / Maint
    plan_status: str = "Active"  # Active / Stop
    main_version: str = "v1.0"  # 主版本字符串
    state: str = "完整"  # 绿/黄/红状态文本

    # 3. 核心数据 (JSON Serialized)
    # 存储工序状态: {"Mesh": {"ver": "v1.0", "status": "Green"}, ...}
    nodes_json: str = "{}"

    # 存储依赖标签: ["TagA", "TagB"]
    tags_json: str = "[]"

    # 存储上游依赖关系
    upstream_json: str = "[]"

    # 存储宿主关系
    hosts_json: str = "[]"

    # 4. 交互区
    pending_quest: Optional[str] = ""  # PM 输入的指令
    log_history: str = ""  # 变更日志文本

    # 5. 资源
    avatar_path: Optional[str] = None  # 相对路径 e.g. "avatars/sniper.png"

    # 6. 时间戳
    updated_at: datetime = Field(default_factory=datetime.now)
    created_at: datetime = Field(default_factory=datetime.now)


__all__ = ["AssetTable"]
