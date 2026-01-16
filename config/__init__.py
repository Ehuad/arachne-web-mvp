"""Config package - 配置模块。"""

from .settings import BASE_DIR, Settings
from .rules import (
    COMMAND_ATTACK,
    COMMAND_FIX,
    COMMAND_LOCK,
    COMMAND_PREFIX,
    SUPPORTED_COMMANDS,
)

__all__ = [
    "BASE_DIR",
    "Settings",
    "COMMAND_ATTACK",
    "COMMAND_FIX",
    "COMMAND_LOCK",
    "COMMAND_PREFIX",
    "SUPPORTED_COMMANDS",
]
