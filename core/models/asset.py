from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, Field, field_validator

from .enums import AssetState
from .ids import AssetId
from .version import Version


class Node(BaseModel):
    """工序节点，表示资产在某个步骤的状态。"""

    name: str
    version: Version
    status: AssetState


class Asset(BaseModel):
    """资产聚合根，聚合元数据与工序节点。"""

    id: AssetId
    category: str
    sub_type: str = ""  # 资产子类型，用于选择对应的模板
    lifecycle: str
    plan_status: str
    main_version: Version
    nodes: Dict[str, Node] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    pending_quest: str = ""  # 对应 Excel 的 quest 列
    log: str = ""  # 处理日志/建议记录

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: List[str]) -> List[str]:
        """简单的标签规范化：去两端空白并去重，保持原始顺序。"""

        seen: set[str] = set()
        normalized: List[str] = []
        for item in value:
            item_norm = item.strip()
            if not item_norm:
                continue
            if item_norm in seen:
                continue
            seen.add(item_norm)
            normalized.append(item_norm)
        return normalized


__all__ = ["Node", "Asset"]
