"""模板管理服务。

从 YAML 配置加载模板定义，提供依赖图谱查询。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from loguru import logger

from config.settings import BASE_DIR


def _build_alias_map(column_definitions: Dict[str, str]) -> Dict[str, str]:
    """构建反向别名映射表。

    支持多种输入方式:
    - 中文名: "模型" -> "mesh_v_A"
    - 英文前缀: "mesh" -> "mesh_v_A"
    - 完整键名: "mesh_v_A" -> "mesh_v_A"

    Args:
        column_definitions: {内部键: 中文显示名} 字典

    Returns:
        {别名: 内部键} 反向映射字典
    """
    alias_map: Dict[str, str] = {}

    for key, label in column_definitions.items():
        # 1. 中文名 -> 内部键
        alias_map[label] = key
        alias_map[label.lower()] = key

        # 2. 完整键名 (大小写不敏感)
        alias_map[key] = key
        alias_map[key.lower()] = key

        # 3. 英文前缀 (去掉 _v_X 后缀)
        # e.g., "mesh_v_A" -> "mesh"
        if "_v_" in key:
            prefix = key.split("_v_")[0]
            alias_map[prefix] = key
            alias_map[prefix.lower()] = key
            alias_map[prefix.capitalize()] = key

    return alias_map


@dataclass
class TemplateSchema:
    """模板 Schema 数据类。"""

    name: str
    category: str
    sub_type: str
    description: str
    columns: List[str]
    labels: Dict[str, str]
    dependencies: Dict[str, List[str]]

    def get_topological_order(self) -> List[str]:
        """返回拓扑排序后的列顺序。

        使用 Kahn's 算法进行拓扑排序。
        """
        # 构建入度表
        in_degree: Dict[str, int] = {col: 0 for col in self.columns}
        for downstream, upstreams in self.dependencies.items():
            if downstream in in_degree:
                in_degree[downstream] = len(upstreams)

        # 找出所有起点 (入度为0)
        queue = [col for col in self.columns if in_degree[col] == 0]
        result: List[str] = []

        while queue:
            node = queue.pop(0)
            result.append(node)

            # 更新下游节点的入度
            for downstream, upstreams in self.dependencies.items():
                if node in upstreams and downstream in in_degree:
                    in_degree[downstream] -= 1
                    if in_degree[downstream] == 0:
                        queue.append(downstream)

        # 如果结果长度不等于列数，存在循环依赖
        if len(result) != len(self.columns):
            logger.warning(
                f"Template {self.name} has circular dependencies, using column order"
            )
            return self.columns

        return result


class TemplateService:
    """模板管理服务。

    单例模式，负责加载和缓存 YAML 模板配置。
    """

    _instance: Optional["TemplateService"] = None
    _initialized: bool = False

    def __new__(cls, config_path: Optional[Path] = None) -> "TemplateService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config_path: Optional[Path] = None) -> None:
        if self._initialized:
            return

        self._config_path = config_path or (BASE_DIR / "config" / "templates.yaml")
        self._schemas: Dict[str, TemplateSchema] = {}
        self._node_name_map: Dict[str, str] = {}
        self._alias_map: Dict[str, str] = {}  # 反向别名映射
        self._default_schema: Optional[TemplateSchema] = None

        self._load_config()
        TemplateService._initialized = True

    def _load_config(self) -> None:
        """加载 YAML 配置文件。"""
        if not self._config_path.exists():
            logger.warning(f"Template config not found: {self._config_path}")
            self._create_default_schema()
            return

        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)

            # 加载节点名称映射
            self._node_name_map = config.get("node_name_map", {})

            # 加载列定义并构建反向别名映射
            column_definitions = config.get("column_definitions", {})
            self._alias_map = _build_alias_map(column_definitions)
            logger.debug(f"Built alias map with {len(self._alias_map)} entries")

            # 加载所有 schema
            schemas = config.get("schemas", {})
            for name, schema_data in schemas.items():
                schema = self._parse_schema(name, schema_data)
                self._schemas[name] = schema

                # 记录默认 schema
                if schema.category == "_default":
                    self._default_schema = schema

            logger.info(f"Loaded {len(self._schemas)} template schemas")

        except Exception as e:
            logger.error(f"Failed to load template config: {e}")
            self._create_default_schema()

    def _parse_schema(self, name: str, data: Dict[str, Any]) -> TemplateSchema:
        """解析单个 schema 定义。"""
        return TemplateSchema(
            name=name,
            category=data.get("category", name),
            sub_type=data.get("sub_type", ""),
            description=data.get("description", ""),
            columns=data.get("columns", []),
            labels=data.get("labels", {}),
            dependencies=data.get("dependencies", {}),
        )

    def _create_default_schema(self) -> None:
        """创建默认 schema (Fallback)。"""
        self._default_schema = TemplateSchema(
            name="Default",
            category="_default",
            sub_type="_default",
            description="Default linear pipeline",
            columns=["phase1_v", "phase2_v", "phase3_v"],
            labels={
                "phase1_v": "阶段1",
                "phase2_v": "阶段2",
                "phase3_v": "阶段3",
            },
            dependencies={
                "phase2_v": ["phase1_v"],
                "phase3_v": ["phase2_v"],
            },
        )
        self._schemas["Default"] = self._default_schema

    def get_schema(
        self, category: str, sub_type: Optional[str] = None
    ) -> TemplateSchema:
        """根据 category 和 sub_type 获取对应的 schema。

        查找优先级:
        1. 精确匹配 (category + sub_type)
        2. category 匹配
        3. 默认 schema

        Args:
            category: 资产类别
            sub_type: 资产子类型 (可选)

        Returns:
            匹配的 TemplateSchema
        """
        # 1. 尝试精确匹配
        for schema in self._schemas.values():
            if schema.category == category:
                if sub_type is None or schema.sub_type == sub_type:
                    return schema

        # 2. 尝试按名称匹配
        if category in self._schemas:
            return self._schemas[category]

        # 3. Fallback 到默认
        logger.debug(f"No schema found for {category}/{sub_type}, using default")
        return self._default_schema or self._create_and_return_default()

    def _create_and_return_default(self) -> TemplateSchema:
        """创建并返回默认 schema。"""
        self._create_default_schema()
        return self._default_schema  # type: ignore

    def get_dependencies(
        self, category: str, sub_type: Optional[str] = None
    ) -> Dict[str, List[str]]:
        """获取指定资产类型的依赖图谱。

        Args:
            category: 资产类别
            sub_type: 资产子类型 (可选)

        Returns:
            依赖图谱 {下游节点: [上游节点列表]}
        """
        schema = self.get_schema(category, sub_type)
        return schema.dependencies

    def get_topological_order(
        self, category: str, sub_type: Optional[str] = None
    ) -> List[str]:
        """获取指定资产类型的拓扑排序列顺序。

        Args:
            category: 资产类别
            sub_type: 资产子类型 (可选)

        Returns:
            按依赖顺序排列的列名列表
        """
        schema = self.get_schema(category, sub_type)
        return schema.get_topological_order()

    def get_node_name(self, node_key: str) -> str:
        """获取节点的中文显示名。

        Args:
            node_key: 节点键名 (如 "mesh_v_A")

        Returns:
            中文显示名，找不到则返回原键名
        """
        return self._node_name_map.get(node_key, node_key)

    def get_alias_map(self) -> Dict[str, str]:
        """获取反向别名映射表。

        Returns:
            {别名: 内部键} 字典
        """
        return self._alias_map.copy()

    def resolve_step_alias(self, alias: str) -> Optional[str]:
        """将用户输入的别名解析为内部节点键名。

        支持多种输入格式:
        - 中文名: "模型" -> "mesh_v_A"
        - 英文前缀: "mesh" -> "mesh_v_A"
        - 完整键名: "mesh_v_A" -> "mesh_v_A"

        Args:
            alias: 用户输入的别名

        Returns:
            内部节点键名，找不到返回 None
        """
        # 先尝试精确匹配
        if alias in self._alias_map:
            return self._alias_map[alias]

        # 再尝试小写匹配
        alias_lower = alias.lower()
        if alias_lower in self._alias_map:
            return self._alias_map[alias_lower]

        return None

    def list_schemas(self) -> List[str]:
        """列出所有可用的 schema 名称。"""
        return list(self._schemas.keys())

    @classmethod
    def reset(cls) -> None:
        """重置单例 (用于测试)。"""
        cls._instance = None
        cls._initialized = False


# 便捷函数
@lru_cache(maxsize=32)
def get_template_service(config_path: Optional[str] = None) -> TemplateService:
    """获取 TemplateService 实例。

    Args:
        config_path: 配置文件路径 (可选)

    Returns:
        TemplateService 实例
    """
    path = Path(config_path) if config_path else None
    return TemplateService(path)


__all__ = ["TemplateService", "TemplateSchema", "get_template_service"]
