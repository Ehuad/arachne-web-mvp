from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent

# 提前加载 .env，供 Settings 使用
load_dotenv(BASE_DIR / ".env", override=False)


class Settings(BaseSettings):
    """全局配置对象，通过环境变量和 .env 文件驱动。"""

    data_dir: Path = BASE_DIR / "data"
    logs_dir: Path = BASE_DIR / "logs"
    db_path: Path = BASE_DIR / "arachne.db"
    env: str = "dev"

    model_config = SettingsConfigDict(
        env_prefix="ARACHNE_",
        env_file=".env",
        extra="ignore",
    )


__all__ = ["Settings", "BASE_DIR"]
