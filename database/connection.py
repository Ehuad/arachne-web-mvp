"""数据库连接管理。

提供数据库引擎创建、会话管理和初始化功能。
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional

from loguru import logger
from sqlmodel import Session, SQLModel, create_engine

from config.settings import Settings

# 全局引擎实例
_engine = None


def get_engine(db_path: Optional[Path] = None):
    """获取或创建数据库引擎。

    Args:
        db_path: 数据库文件路径，默认使用 Settings 配置

    Returns:
        SQLAlchemy Engine 实例
    """
    global _engine

    if _engine is None:
        settings = Settings()
        path = db_path or settings.db_path
        db_url = f"sqlite:///{path}"

        _engine = create_engine(
            db_url,
            echo=False,  # 生产环境关闭 SQL 日志
            connect_args={"check_same_thread": False},  # SQLite 多线程支持
        )
        logger.info(f"Database engine created: {path}")

    return _engine


def init_db(db_path: Optional[Path] = None) -> None:
    """初始化数据库，创建所有表。

    Args:
        db_path: 数据库文件路径，默认使用 Settings 配置
    """
    # 确保导入所有模型以注册到 SQLModel.metadata
    from .models import AssetTable  # noqa: F401

    engine = get_engine(db_path)
    SQLModel.metadata.create_all(engine)
    logger.info("Database tables created successfully")


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """获取数据库会话的上下文管理器。

    Usage:
        with get_session() as session:
            session.add(asset)
            session.commit()

    Yields:
        Session: SQLModel 数据库会话
    """
    engine = get_engine()
    with Session(engine) as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise


def reset_engine() -> None:
    """重置全局引擎（用于测试）。"""
    global _engine
    if _engine is not None:
        _engine.dispose()
        _engine = None


__all__ = ["get_engine", "init_db", "get_session", "reset_engine"]
