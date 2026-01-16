"""逻辑计算引擎。

基于 DAG 依赖关系和 X.Y 版本法则，计算资产节点的红绿灯状态。
支持从 YAML 模板动态加载依赖关系。
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from loguru import logger

from config.rules import (
    COMMAND_ATTACK,
    COMMAND_FIX,
    COMMAND_LOCK,
    COMMAND_PREFIX,
    SUPPORTED_COMMANDS,
)
from core.models.asset import Asset, Node
from core.models.enums import AssetState
from core.models.version import Version

from .template_service import TemplateService


@dataclass
class CommandResult:
    """指令解析结果。"""

    action: str  # Attack, Fix, Lock
    step: Optional[str]  # 工序名称 (Attack/Fix 时必填)
    version: Version  # 目标版本
    raw: str  # 原始指令文本


@dataclass
class StatusAdvice:
    """状态计算建议。"""

    step: str  # 工序名称
    state: AssetState  # 计算出的状态
    message: str  # 建议文本


@dataclass
class CalculationResult:
    """计算结果封装。"""

    asset: Asset
    advices: List[StatusAdvice] = field(default_factory=list)
    command_applied: Optional[CommandResult] = None
    errors: List[str] = field(default_factory=list)


class LogicEngine:
    """上下文敏感的逻辑计算引擎。

    核心职责:
    1. 解析并应用 quest 列指令
    2. 根据资产类型动态获取依赖图谱
    3. 按拓扑顺序计算每个节点的红绿灯状态
    4. 生成建议文本

    依赖注入:
    - 通过 TemplateService 获取资产专属的 DAG
    """

    # 指令解析正则: "> Action Step vX.Y" 或 "> Lock vX.Y"
    _COMMAND_PATTERN = re.compile(
        r"^\s*>\s*(\w+)\s*(?::?\s*)?(\w+)?\s*(v?\d+\.?\d*)?",
        re.IGNORECASE,
    )

    def __init__(self, template_service: Optional[TemplateService] = None) -> None:
        """初始化逻辑引擎。

        Args:
            template_service: 模板服务实例，若为 None 则使用默认单例
        """
        self._template_service = template_service or TemplateService()

    def calculate_asset_status(self, asset: Asset) -> CalculationResult:
        """计算资产所有节点的状态。

        会根据 asset.category 和 asset.sub_type 动态选择对应的
        依赖图谱进行计算。

        Args:
            asset: 原始 Asset 对象

        Returns:
            CalculationResult 包含更新后的 Asset、建议和错误信息
        """
        # 深拷贝以避免修改原始对象
        result_asset = deepcopy(asset)
        advices: List[StatusAdvice] = []
        errors: List[str] = []
        command_applied: Optional[CommandResult] = None

        # 1. 获取该资产类型的依赖图谱
        dependency_map = self._get_dependency_map(asset)
        topological_order = self._get_topological_order(asset)

        logger.debug(
            f"Asset {asset.id}: using template for {asset.category}/{asset.sub_type}"
        )

        # 2. 指令预处理
        if result_asset.pending_quest.strip():
            cmd_result = self._parse_command(result_asset.pending_quest)
            if cmd_result:
                try:
                    self._apply_command(result_asset, cmd_result)
                    command_applied = cmd_result
                    logger.info(
                        f"Applied command: {cmd_result.action} on {asset.id}"
                    )
                except ValueError as e:
                    errors.append(str(e))
                    logger.warning(f"Command error for {asset.id}: {e}")

        # 3. 按拓扑顺序计算状态
        for step in topological_order:
            if step not in result_asset.nodes:
                continue

            node = result_asset.nodes[step]
            state, advice_msg = self._calculate_node_state(
                result_asset, step, dependency_map
            )

            # 更新节点状态
            result_asset.nodes[step] = Node(
                name=node.name,
                version=node.version,
                status=state,
            )

            # 生成建议
            if advice_msg:
                advices.append(
                    StatusAdvice(step=step, state=state, message=advice_msg)
                )

        # 4. 记录建议到资产日志
        if advices:
            log_lines = [a.message for a in advices]
            result_asset.log = "; ".join(log_lines)

        return CalculationResult(
            asset=result_asset,
            advices=advices,
            command_applied=command_applied,
            errors=errors,
        )

    def _get_dependency_map(self, asset: Asset) -> Dict[str, List[str]]:
        """获取资产对应的依赖图谱。

        Args:
            asset: 资产对象

        Returns:
            依赖图谱 {下游节点: [上游节点列表]}
        """
        return self._template_service.get_dependencies(
            asset.category, asset.sub_type or None
        )

    def _get_topological_order(self, asset: Asset) -> List[str]:
        """获取资产对应的拓扑排序列顺序。

        会合并模板定义的顺序和资产实际拥有的节点，
        确保所有节点都被处理。

        Args:
            asset: 资产对象

        Returns:
            按依赖顺序排列的节点名列表
        """
        template_order = self._template_service.get_topological_order(
            asset.category, asset.sub_type or None
        )

        # 收集所有需要处理的节点
        all_nodes = set(asset.nodes.keys())
        result: List[str] = []

        # 先按模板顺序添加
        for node in template_order:
            if node in all_nodes:
                result.append(node)
                all_nodes.remove(node)

        # 剩余节点追加到末尾 (无依赖的节点)
        result.extend(sorted(all_nodes))

        return result

    def _get_node_name(self, node_key: str) -> str:
        """获取节点的中文显示名。"""
        return self._template_service.get_node_name(node_key)

    def _parse_command(self, quest: str) -> Optional[CommandResult]:
        """解析 quest 列指令。

        支持格式:
        - "> Attack mesh_v_A v2.0"
        - "> Fix: rig_v_A v1.1"
        - "> Lock v1.0"

        Args:
            quest: 原始指令文本

        Returns:
            CommandResult 或 None (非指令文本)
        """
        quest = quest.strip()
        if not quest.startswith(COMMAND_PREFIX):
            return None

        match = self._COMMAND_PATTERN.match(quest)
        if not match:
            logger.warning(f"Invalid command format: {quest}")
            return None

        action = match.group(1)
        step = match.group(2)
        version_str = match.group(3)

        # 验证动作
        action_upper = action.upper()
        matched_action = None
        for cmd in SUPPORTED_COMMANDS:
            if cmd.upper() == action_upper:
                matched_action = cmd
                break

        if not matched_action:
            logger.warning(f"Unknown command action: {action}")
            return None

        # 解析版本
        if version_str:
            try:
                version = self._parse_version(version_str)
            except ValueError:
                logger.warning(f"Invalid version in command: {version_str}")
                return None
        else:
            # 默认版本 v1.0
            version = Version(major=1, minor=0)

        return CommandResult(
            action=matched_action,
            step=step,
            version=version,
            raw=quest,
        )

    def _parse_version(self, version_str: str) -> Version:
        """解析版本字符串。"""
        text = version_str.strip()
        if text.lower().startswith("v"):
            text = text[1:]

        # 处理 "2" -> "2.0"
        if "." not in text:
            text = f"{text}.0"

        return Version.from_str(f"v{text}")

    def _apply_command(self, asset: Asset, cmd: CommandResult) -> None:
        """应用指令到资产。

        Args:
            asset: 目标资产 (会被直接修改)
            cmd: 解析后的指令

        Raises:
            ValueError: 指令无法应用时
        """
        if cmd.action in (COMMAND_ATTACK, COMMAND_FIX):
            # 更新指定工序版本
            if not cmd.step:
                raise ValueError(f"{cmd.action} command requires step name")

            # 查找匹配的节点 (支持大小写不敏感和多种格式)
            step_key = self._find_node_key(asset, cmd.step)

            if not step_key:
                raise ValueError(f"Unknown step: {cmd.step}")

            old_node = asset.nodes[step_key]
            asset.nodes[step_key] = Node(
                name=old_node.name,
                version=cmd.version,
                status=old_node.status,
            )
            logger.debug(
                f"Updated {step_key} to {cmd.version} via {cmd.action}"
            )

        elif cmd.action == COMMAND_LOCK:
            # Lock 设置主版本目标
            asset.plan_status = f"Locked@{cmd.version}"
            logger.debug(f"Set plan_status to Locked@{cmd.version}")

        # 清空已消费的指令，记录到日志
        asset.pending_quest = ""

    def _find_node_key(self, asset: Asset, step: str) -> Optional[str]:
        """查找匹配的节点键名。

        支持多种匹配方式:
        1. 精确匹配 (mesh_v_A)
        2. 首字母大写匹配 (Mesh -> mesh_v_A)
        3. 前缀匹配 (mesh -> mesh_v_A)

        Args:
            asset: 资产对象
            step: 用户输入的步骤名

        Returns:
            匹配的节点键名，找不到返回 None
        """
        step_lower = step.lower()

        for key in asset.nodes.keys():
            # 精确匹配
            if key == step:
                return key
            # 大小写不敏感匹配
            if key.lower() == step_lower:
                return key
            # 前缀匹配 (mesh -> mesh_v_A)
            if key.lower().startswith(step_lower + "_"):
                return key
            # 旧格式兼容 (Mesh -> mesh_v_A)
            if key.lower().startswith(step_lower.lower()):
                return key

        return None

    def _calculate_node_state(
        self,
        asset: Asset,
        step: str,
        dependency_map: Dict[str, List[str]],
    ) -> Tuple[AssetState, str]:
        """计算单个节点的状态。

        Traffic Light Protocol:
        - Blocked: 上游版本为 0/None
        - Red (Broken): 上游主版本 > 我的主版本 (Major Change)
        - Yellow (Outdated): 主版本一致，但上游子版本 > 我的子版本 (Minor Change)
        - Blue (Ahead): 我的主版本 > 上游主版本
        - Green: 完全一致

        Args:
            asset: 资产对象
            step: 当前工序名称
            dependency_map: 依赖图谱

        Returns:
            (状态, 建议文本)
        """
        node = asset.nodes.get(step)
        if not node:
            return AssetState.BLOCKED, ""

        my_version = node.version
        dependencies = dependency_map.get(step, [])

        # 无依赖 = 起点节点
        if not dependencies:
            # 起点节点: 版本为0则Blocked，否则Green
            if my_version.major == 0 and my_version.minor == 0:
                return AssetState.BLOCKED, ""
            return AssetState.GREEN, ""

        # 检查所有上游依赖
        worst_state = AssetState.GREEN
        advice_parts: List[str] = []
        step_cn = self._get_node_name(step)

        for parent_step in dependencies:
            parent_node = asset.nodes.get(parent_step)

            # 上游不存在或版本为0 -> Blocked
            if not parent_node:
                parent_cn = self._get_node_name(parent_step)
                return (
                    AssetState.BLOCKED,
                    f"[{step_cn}] 阻塞: 缺少上游 {parent_cn}",
                )

            parent_version = parent_node.version
            if parent_version.major == 0 and parent_version.minor == 0:
                parent_cn = self._get_node_name(parent_step)
                return (
                    AssetState.BLOCKED,
                    f"[{step_cn}] 阻塞: {parent_cn} 未启动",
                )

            # 版本比对
            state, msg = self._compare_versions(
                my_version, parent_version, step, parent_step
            )

            # 记录最严重的状态
            if self._state_severity(state) > self._state_severity(worst_state):
                worst_state = state

            if msg:
                advice_parts.append(msg)

        advice = "; ".join(advice_parts) if advice_parts else ""
        return worst_state, advice

    def _compare_versions(
        self,
        my_version: Version,
        parent_version: Version,
        my_step: str,
        parent_step: str,
    ) -> Tuple[AssetState, str]:
        """比较版本并返回状态。

        Args:
            my_version: 当前节点版本
            parent_version: 上游节点版本
            my_step: 当前工序名
            parent_step: 上游工序名

        Returns:
            (状态, 建议文本)
        """
        my_cn = self._get_node_name(my_step)
        parent_cn = self._get_node_name(parent_step)

        # Red: 上游主版本 > 我的主版本 (破坏性更新)
        if parent_version.major > my_version.major:
            return (
                AssetState.RED,
                f"[{my_cn}] 需重构: 响应 {parent_cn} {parent_version}",
            )

        # Blue: 我的主版本 > 上游主版本 (我领先)
        if my_version.major > parent_version.major:
            return (
                AssetState.BLUE,
                f"[{my_cn}] 领先: 超前于 {parent_cn} {parent_version}",
            )

        # 主版本相同，比较子版本
        # Yellow: 上游子版本 > 我的子版本 (优化性更新)
        if parent_version.minor > my_version.minor:
            return (
                AssetState.YELLOW,
                f"[{my_cn}] 需更新: 响应 {parent_cn} {parent_version}",
            )

        # Green: 完全同步
        return AssetState.GREEN, ""

    def _state_severity(self, state: AssetState) -> int:
        """返回状态严重程度 (用于取最严重状态)。"""
        severity_map = {
            AssetState.GREEN: 0,
            AssetState.BLUE: 1,
            AssetState.YELLOW: 2,
            AssetState.RED: 3,
            AssetState.BLOCKED: 4,
        }
        return severity_map.get(state, 0)


__all__ = ["LogicEngine", "CalculationResult", "CommandResult", "StatusAdvice"]
