from enum import Enum


class AssetState(str, Enum):
    """资产状态枚举（红黄蓝绿等）。"""

    GREEN = "Green"
    YELLOW = "Yellow"
    RED = "Red"
    BLUE = "Blue"
    BLOCKED = "Blocked"


class StandardStep(str, Enum):
    """标准工序名称枚举，用于模板和测试。"""

    MESH = "Mesh"
    RIG = "Rig"
    ANIM = "Anim"


__all__ = ["AssetState", "StandardStep"]
