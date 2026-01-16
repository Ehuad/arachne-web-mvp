"""业务规则配置模块。

定义工序依赖图谱、节点名称映射等核心业务规则。
"""

from __future__ import annotations

from typing import Dict, List

# ============================================================================
# 工序依赖图谱 (DAG)
# ============================================================================
# 键: 当前工序名称
# 值: 该工序依赖的上游工序列表 (必须全部完成才能开始)
#
# 拓扑顺序: Concept -> Mesh -> Rig -> Anim -> VFX -> Render -> Comp
# 空列表 [] 表示该工序是起点，无上游依赖

DEPENDENCY_MAP: Dict[str, List[str]] = {
    # 概念设计 - 起点，无依赖
    "Concept": [],
    # 模型 - 依赖概念设计
    "Mesh": ["Concept"],
    # 绑定 - 依赖模型
    "Rig": ["Mesh"],
    # 动画 - 依赖绑定
    "Anim": ["Rig"],
    # 特效 - 依赖动画和模型 (多重依赖)
    "VFX": ["Anim", "Mesh"],
    # 渲染 - 依赖动画和特效
    "Render": ["Anim", "VFX"],
    # 合成 - 依赖渲染
    "Comp": ["Render"],
}

# ============================================================================
# 工序拓扑顺序
# ============================================================================
# 按依赖关系排列的工序顺序，用于遍历计算状态
# 确保上游工序在下游之前处理

TOPOLOGICAL_ORDER: List[str] = [
    "Concept",
    "Mesh",
    "Rig",
    "Anim",
    "VFX",
    "Render",
    "Comp",
]

# ============================================================================
# 节点名称映射 (英文 -> 中文)
# ============================================================================
# 用于生成用户友好的建议文本

NODE_NAME_MAP: Dict[str, str] = {
    "Concept": "概念",
    "Mesh": "模型",
    "Rig": "绑定",
    "Anim": "动画",
    "VFX": "特效",
    "Render": "渲染",
    "Comp": "合成",
}

# ============================================================================
# 指令关键字
# ============================================================================
# 支持的 quest 列指令前缀

COMMAND_PREFIX = ">"  # 指令必须以此开头
COMMAND_ATTACK = "Attack"  # 主动更新版本
COMMAND_FIX = "Fix"  # 修复性更新 (语义不同，动作一致)
COMMAND_LOCK = "Lock"  # 锁定目标版本

# 所有支持的指令动词
SUPPORTED_COMMANDS: List[str] = [COMMAND_ATTACK, COMMAND_FIX, COMMAND_LOCK]


__all__ = [
    "DEPENDENCY_MAP",
    "TOPOLOGICAL_ORDER",
    "NODE_NAME_MAP",
    "COMMAND_PREFIX",
    "COMMAND_ATTACK",
    "COMMAND_FIX",
    "COMMAND_LOCK",
    "SUPPORTED_COMMANDS",
]
